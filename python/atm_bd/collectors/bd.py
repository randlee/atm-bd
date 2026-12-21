"""bd collector: one phase's bead rows and their readiness, within the caller's timeout.

Two phase-scoped reads run in parallel: `bd list --all` (every bead, every state) and `bd ready` (bd's own
readiness, the source of truth). bd commonly takes 20-30 s under dev load and times out when the host is
CPU-bound, which is why queues prints the host line next to any bd alert. Only `bd list`'s output is cached,
in `.atm-bd/bead-queues/<root>.beads.json` as {rows, read_at}, rewritten whole after every successful list;
`bd ready` is never cached, so the file is always one query's snapshot.

| bd list | bd ready | rows from              | readiness from                      | cache file |
|---------|----------|------------------------|-------------------------------------|------------|
| ok      | ok       | fresh                  | bd                                  | written    |
| ok      | timeout  | fresh                  | ready_ids(rows), marked computed    | written    |
| timeout | ok       | the cache file (stale) | bd                                  | unchanged  |
| timeout | timeout  | the cache file (stale) | ready_ids(cached rows), computed    | unchanged  |
With no cache file and a failed list, rows are None and the caller shows `?` for bead-state queues.

Root check, data["root"] = present | missing | unlabeled | undetermined (Rand 2026-12-20): with no cache file,
`bd --readonly show <root> --json` runs in parallel with list and ready under the same deadline; with a cache file,
only when list succeeded without the root, within the time left. bd show matches id prefixes, so "ambiguous issue
ID" or a reply whose id is not the root means the root is missing. Every call gets the time left before `deadline`
(a clock() value, --timeout from the start of queues); no call starts past it.
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from atm_bd.collectors import Failure, Result
from atm_bd.orchestration import command
from atm_bd.orchestration.result import Err, Timeout
from atm_bd.ready import ready_ids

SOURCE = "bd"


FIX = "bd failed: retry; if it repeats run bd doctor"


def _late(seconds: float) -> str:
    return f"bd did not answer within {seconds:g}s: check the dolt server (bd doctor) and host load, then rerun"


def _read(argv: list[str], repo: Path, runner, timeout_s: float) -> list[dict[str, Any]] | Failure:
    if timeout_s <= 0:  # Rand: no call starts past the deadline
        return Failure(SOURCE, f"{' '.join(argv)}: not started, the --timeout deadline had passed", _late(0))
    done = runner(argv, FIX, cwd=repo, env=command.repo_env(), timeout_s=timeout_s)
    if isinstance(done, Err):
        error = done.error  # the fix names the failure kind: a timeout, or bd failing (#609 dolt drop)
        fix = _late(error.seconds) if isinstance(error, Timeout) else FIX
        return Failure(SOURCE, f"{' '.join(argv)}: {error.kind} {getattr(error, 'stderr', '')}".strip(), fix)
    try:
        rows = json.loads(done.value.stdout or "[]")
    except ValueError as error:
        return Failure(SOURCE, f"{' '.join(argv)}: invalid JSON ({error})", "bd returned invalid JSON: " + FIX)
    if not isinstance(rows, list) or any(not isinstance(row, dict) or not row.get("id") for row in rows):
        return Failure(
            SOURCE, f"{' '.join(argv)}: expected a JSON array of beads with ids", "bd returned unexpected JSON: " + FIX
        )
    return rows


def _write(path: Path, rows: list[dict[str, Any]], read_at: str) -> Failure | None:
    """Replace the whole file (temp file, then os.replace); never an edit in place."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not (ignore := path.parent / ".gitignore").exists():
            ignore.write_text("*\n", encoding="utf-8")
        fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump({"rows": rows, "read_at": read_at}, out)
        os.replace(tmp, path)
    except OSError as error:
        return Failure(SOURCE, f"{path}: {error}", f"make {path.parent} writable, then rerun")
    return None


def _show(root: str, phase: str, repo: Path, runner, timeout_s: float) -> tuple[str, dict[str, Any] | None]:
    """The root's state and, when bd found it, its row (so a closed phase shows as closed without list)."""
    if timeout_s <= 0:
        return "undetermined", None
    done = runner(
        ["bd", "--readonly", "show", root, "--json"], FIX, cwd=repo, env=command.repo_env(), timeout_s=timeout_s
    )
    if isinstance(done, Err):
        text = getattr(done.error, "stderr", "")
        # bd show matches id prefixes (Rand): "ambiguous issue ID" means no bead has exactly the root's id.
        return ("missing" if "ambiguous issue ID" in text or "not found" in text else "undetermined"), None
    try:
        found = json.loads(done.value.stdout or "[]")
    except ValueError:
        return "undetermined", None
    row = (found or [{}])[0] if isinstance(found, list) else found
    if not isinstance(row, dict) or row.get("id") != root:
        return "missing", None
    return ("present" if f"phase-{phase}" in (row.get("labels") or []) else "unlabeled"), row


def _cached(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("rows"), list) else None


def collect(
    phase: str,
    root: str,
    repo: Path,
    timeout_s: float = 30,
    runner=command.run,
    now: datetime | None = None,
    deadline: float | None = None,
    clock=time.monotonic,
) -> Result:
    """data = {rows, ready, read_at, stale, ready_source, root}; failures go in data["failures"] (Result.failure
    holds the first, for callers that only check one)."""
    now = now or datetime.now(UTC)
    deadline = clock() + timeout_s if deadline is None else deadline
    scope = ["-l", f"phase-{phase}", "--exclude-label", "anchor", "-n", "0", "--json"]
    path = repo / ".atm-bd" / "bead-queues" / f"{root}.beads.json"
    no_cache = not path.exists()
    with ThreadPoolExecutor(3) as pool:
        listed = pool.submit(_read, ["bd", "--readonly", "list", "--all", *scope], repo, runner, deadline - clock())
        readied = pool.submit(_read, ["bd", "--readonly", "ready", *scope], repo, runner, deadline - clock())
        shown = pool.submit(_show, root, phase, repo, runner, deadline - clock()) if no_cache else None
        rows = listed.result()
        if isinstance(rows, list) and any(row["id"] == root for row in rows):
            root_state, root_row = "present", None
        elif shown is None and isinstance(rows, list):  # cache file: ask only now, with the time left
            root_state, root_row = _show(root, phase, repo, runner, deadline - clock())
        else:  # with a cache file and a failed list, the caller decides from the cached rows
            root_state, root_row = shown.result() if shown else ("undetermined", None)
        ready = readied.result()
    failures = [value for value in (rows, ready) if isinstance(value, Failure)]
    read_at, stale = now.isoformat(timespec="seconds"), False
    if isinstance(rows, list):
        if written := _write(path, rows, read_at):
            failures.append(written)
    elif cache := _cached(path):
        rows, read_at, stale = cache["rows"], cache.get("read_at", "unknown"), True
    else:
        rows, read_at = None, None
    if isinstance(ready, list):
        ids, source = {row["id"] for row in ready}, "bd"
    else:
        ids, source = (ready_ids(rows, now) if rows is not None else None), "computed"
    data = {
        "rows": rows,
        "ready": ids,
        "read_at": read_at,
        "stale": stale,
        "ready_source": source,
        "failures": failures,
        "root": root_state,
        "root_row": root_row,
    }
    return Result(SOURCE, data, failures[0] if failures else None)
