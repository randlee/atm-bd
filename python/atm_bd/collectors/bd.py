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

Deadline (owner: a hook has 2.5 s and a cron 30 s, so the caller sets it): each call gets the time left, never more
than `timeout_s`; a call with no time left is not run and counts as timed out.
Root (owner): with no cache file, `bd show <root>` runs in parallel with list and ready; with a cache file, only when
list succeeded without the root, in the time left. bd matches id prefixes, so "ambiguous", "not found" or an id that
is not exactly the root means missing. data["root"]: ok | missing | unlabeled (show found it, list did not) |
undetermined (no time left or no answer); data["root_row"]: the show row when it answered.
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

from .. import command
from ..command import CommandFailed, Err
from ..ready import ready_ids
from . import Failure, Result

SOURCE = "bd"


def _left(timeout_s: float, deadline: float | None, clock) -> float:
    return timeout_s if deadline is None else min(timeout_s, deadline - clock())


def _call(argv: list[str], repo: Path, runner, left) -> Any:
    fix = "bd did not answer in time: check the dolt server (bd doctor) and host load, then rerun"
    if (seconds := left()) <= 0:
        return Failure(SOURCE, f"{' '.join(argv)}: timeout (no time left before the deadline)", fix), None
    return fix, runner(argv, fix, cwd=repo, env=command.repo_env(), timeout_s=seconds)


def _read(argv: list[str], repo: Path, runner, left) -> list[dict[str, Any]] | Failure:
    fix, done = _call(argv, repo, runner, left)
    if done is None:
        return fix
    if isinstance(done, Err):
        return Failure(SOURCE, f"{' '.join(argv)}: {done.error.kind} {getattr(done.error, 'stderr', '')}".strip(), fix)
    try:
        rows = json.loads(done.value.stdout or "[]")
    except ValueError as error:
        return Failure(SOURCE, f"{' '.join(argv)}: invalid JSON ({error})", fix)
    if not isinstance(rows, list) or any(not isinstance(row, dict) or not row.get("id") for row in rows):
        return Failure(SOURCE, f"{' '.join(argv)}: expected a JSON array of beads with ids", fix)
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


def _cached(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("rows"), list) else None


def _show(root: str, repo: Path, runner, left) -> tuple[str, dict[str, Any] | None]:
    """(missing | found | undetermined, the row when bd answered with exactly the root)."""
    _, done = _call(["bd", "--readonly", "show", root, "--json"], repo, runner, left)
    if done is None:
        return "undetermined", None
    if isinstance(done, Err):
        error = done.error
        replied = isinstance(error, CommandFailed) and any(w in error.stderr for w in ("not found", "ambiguous"))
        return ("missing" if replied else "undetermined"), None
    try:
        value = json.loads(done.value.stdout or "[]")
    except ValueError:
        return "undetermined", None
    rows = value if isinstance(value, list) else [value]
    row = next((r for r in rows if isinstance(r, dict) and r.get("id") == root), None)
    return ("found" if row else "missing"), row


def collect(
    phase: str,
    root: str,
    repo: Path,
    timeout_s: int = 30,
    runner=command.run_result,
    now: datetime | None = None,
    deadline: float | None = None,
    clock=time.monotonic,
) -> Result:
    """data = {rows, ready, read_at, stale, ready_source, root, root_row}; failures go in data["failures"]
    (Result.failure holds the first, for callers that only check one)."""
    now = now or datetime.now(UTC)
    scope = ["-l", f"phase-{phase}", "--exclude-label", "anchor", "-n", "0", "--json"]
    path = repo / ".atm-bd" / "bead-queues" / f"{root}.beads.json"
    cached = path.exists()

    def left() -> float:
        return _left(timeout_s, deadline, clock)

    with ThreadPoolExecutor(3) as pool:
        listed = pool.submit(_read, ["bd", "--readonly", "list", "--all", *scope], repo, runner, left)
        readied = pool.submit(_read, ["bd", "--readonly", "ready", *scope], repo, runner, left)
        shown = None if cached else pool.submit(_show, root, repo, runner, left)
    rows, ready = listed.result(), readied.result()
    failures = [value for value in (rows, ready) if isinstance(value, Failure)]
    listed_root = isinstance(rows, list) and any(row["id"] == root for row in rows)
    if listed_root:
        found, root_row = "ok", None
    elif shown is not None:
        found, root_row = shown.result()
    elif isinstance(rows, list):
        found, root_row = _show(root, repo, runner, left)
    else:
        found, root_row = "cached", None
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
    if found == "found":
        # A failed list cannot say whether the label is there; the show row's labels do.
        unlabeled = isinstance(rows, list) or f"phase-{phase}" not in (root_row or {}).get("labels", [])
        found = "unlabeled" if unlabeled else "ok"
    elif found == "cached":
        found = "ok" if rows is not None and any(row["id"] == root for row in rows) else "undetermined"
    data = {
        "rows": rows,
        "ready": ids,
        "read_at": read_at,
        "stale": stale,
        "ready_source": source,
        "failures": failures,
        "root": found,
        "root_row": root_row,
    }
    return Result(SOURCE, data, failures[0] if failures else None)
