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

Deadline (owner: a hook has 2.5 s and a cron 30 s, so the caller sets it): each call runs on command.run_by.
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
from . import Failure, Result, failed

SOURCE = "bd"
_FIX = "bd did not answer in time: check the dolt server (bd doctor) and host load, then rerun"


def cache_path(repo: Path, root: str) -> Path:
    return repo / ".atm-bd" / "bead-queues" / f"{root}.beads.json"


def ensure_ignored(folder: Path) -> None:
    """Create `folder` with a .gitignore of `*`: queues' cache and state files are never committed."""
    folder.mkdir(parents=True, exist_ok=True)
    if not (ignore := folder / ".gitignore").exists():
        ignore.write_text("*\n", encoding="utf-8")


def _write(path: Path, rows: list[dict[str, Any]], read_at: str) -> Failure | None:
    """Replace the whole file (temp file, then os.replace); never an edit in place."""
    try:
        ensure_ignored(path.parent)
        # REQ-ABD-0093: atomic replace of the whole {rows, read_at} file
        fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump({"rows": rows, "read_at": read_at}, out)
        os.replace(tmp, path)
    except (OSError, TypeError, ValueError) as error:
        return Failure(SOURCE, f"{path}: {error}", f"make {path.parent} writable, then rerun")
    return None


def cached(path: Path) -> dict[str, Any] | None:
    """The cache file's {rows, read_at}, keeping only rows that are objects with an id (#609); None when unreadable."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("rows"), list):
        return None
    return data if all(isinstance(row, dict) and row.get("id") for row in data["rows"]) else None


def collect(
    phase,
    root,
    repo: Path,
    timeout_s=30,
    runner=None,
    now=None,
    deadline=None,
    clock=time.monotonic,
    *,
    list_only=False,
    ids=None,
):
    """data = {rows, ready, read_at, stale, ready_source, root, root_row}; failures go in data["failures"]
    (Result.failure holds the first, for callers that only check one)."""
    now = now or datetime.now(UTC)
    # REQ-ABD-0099: every bd read here carries the phase label (scope) or the root id
    scope = ["-l", f"phase-{phase}", "--exclude-label", "anchor", "-n", "0", "--json"]
    path = cache_path(repo, root)
    has_cache = path.exists()

    # REQ-ABD-0094: each bd call is bounded by min(time left, timeout_s) through command.run_by
    def call(argv: list[str]) -> Any:
        try:
            return command.run_by(
                deadline, argv, _FIX, runner=runner, clock=clock, timeout_s=timeout_s, cwd=repo, env=command.repo_env()
            )
        except Exception as error:  # noqa: BLE001 - collector failures must be values
            return Err(CommandFailed("command_failed", tuple(argv), 1, str(error), _FIX))

    def read(argv: list[str]) -> list[dict[str, Any]] | Failure:
        what = " ".join(argv)
        fix = f"Run `{what}` in the repo; check bd is on PATH and the phase beads db opens. Check bd doctor."
        done = call(argv)
        if isinstance(done, Err):
            return failed(SOURCE, what, done.error, fix)
        try:
            rows = json.loads(done.value.stdout)
        except ValueError as error:
            return Failure(SOURCE, f"{what}: invalid JSON ({error})", fix)
        if not isinstance(rows, list) or any(not isinstance(row, dict) or not row.get("id") for row in rows):
            return Failure(SOURCE, f"{what}: expected a JSON array of beads with ids", fix)
        return rows

    show_failures: list[Failure] = []

    def show() -> tuple[str, dict[str, Any] | None]:
        """(missing | found | undetermined, the row when bd answered with exactly the root)."""
        # REQ-ABD-0096: the root state comes from bd show <root>
        done = call(["bd", "--readonly", "show", root, "--json"])
        if isinstance(done, Err):
            error = done.error
            replied = isinstance(error, CommandFailed) and any(w in error.stderr for w in ("not found", "ambiguous"))
            if not replied:
                show_failures.append(failed(SOURCE, f"bd --readonly show {root} --json", error, _FIX))
            return ("missing" if replied else "undetermined"), None
        try:
            value = json.loads(done.value.stdout or "[]")
        except ValueError as error:
            show_failures.append(Failure(SOURCE, f"bd show {root}: invalid JSON ({error})", _FIX))
            return "undetermined", None
        rows = value if isinstance(value, list) else [value]
        row = next((r for r in rows if isinstance(r, dict) and r.get("id") == root), None)
        return ("found" if row else "missing"), row

    if ids is not None:
        rows = read(["bd", "show", *ids, "--json"])
        return Result(None, rows) if isinstance(rows, Failure) else Result({"rows": rows})
    if list_only:
        rows = read(["bd", "--readonly", "list", "--all", *scope])
        failure = rows if isinstance(rows, Failure) else _write(path, rows, now.isoformat(timespec="seconds"))
        if isinstance(rows, Failure):
            rows = (cached(path) or {}).get("rows")
        return Result({"rows": rows}, failure)
    # REQ-ABD-0092: bd ready runs on every collect; its answer is the readiness
    with ThreadPoolExecutor(3) as pool:
        listed = pool.submit(read, ["bd", "--readonly", "list", "--all", *scope])
        readied = pool.submit(read, ["bd", "--readonly", "ready", *scope])
        shown = None if has_cache else pool.submit(show)
    rows, ready = listed.result(), readied.result()
    failures = [value for value in (rows, ready) if isinstance(value, Failure)]
    if isinstance(rows, list) and any(row["id"] == root for row in rows):
        found, root_row = "ok", None
    elif shown is not None:
        found, root_row = shown.result()
    elif isinstance(rows, list):
        found, root_row = show()
    else:
        found, root_row = "cached", None
    read_at, stale = now.isoformat(timespec="seconds"), None
    # REQ-ABD-0093: only a successful list rewrites the cache; a failed list returns cached rows + stale age
    if isinstance(rows, list):
        if written := _write(path, rows, read_at):
            failures.append(written)
    elif cache := cached(path):
        rows, read_at = cache["rows"], cache.get("read_at", "unknown")
        try:  # REQ-ABD-0093: stale is the cache's age in whole seconds, "?" when read_at is missing or unparseable
            stale = int((now - datetime.fromisoformat(read_at)).total_seconds())
        except (TypeError, ValueError):
            stale = "?"
    else:
        rows, read_at = None, None
    # REQ-ABD-0092: bd ready's beads when it answers, else ready_ids(rows) marked computed
    if isinstance(ready, list):
        ids, source = {row["id"] for row in ready}, "bd"
    else:
        ids, source = None, "computed"
        try:  # #609: a malformed row is a Failure at this boundary, never a traceback in queues
            ids = ready_ids(rows, now) if rows is not None else None
        except (KeyError, TypeError, ValueError, AttributeError) as error:
            failures.append(Failure(SOURCE, f"computed readiness: {error!r}", "repair or delete the malformed bead"))
    if found == "found":
        # A failed list cannot say whether the label is there; the show row's labels do.
        unlabeled = isinstance(rows, list) or f"phase-{phase}" not in (root_row or {}).get("labels", [])
        found = "unlabeled" if unlabeled else "ok"
    elif found == "cached":
        found = "ok" if rows is not None and any(row["id"] == root for row in rows) else "undetermined"
    failures.extend(show_failures)
    data = {"rows": rows, "ready": ids, "read_at": read_at, "stale": stale, "ready_source": source}
    data |= {"failures": failures, "root": found, "root_row": root_row}
    return Result(data, failures[0] if failures else None)
