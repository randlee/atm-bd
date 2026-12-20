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
from atm_bd.orchestration.result import Err
from atm_bd.ready import ready_ids

SOURCE = "bd"


def remaining(timeout_s: float, deadline: float | None, clock=time.monotonic) -> float:
    """Seconds a call may take: its own timeout, cut to what is left before the overall deadline."""
    return timeout_s if deadline is None else min(timeout_s, deadline - clock())


def _read(argv: list[str], repo: Path, runner, timeout_s: float) -> list[dict[str, Any]] | Failure:
    fix = "bd did not answer in time: check the dolt server (bd doctor) and host load, then rerun"
    if timeout_s <= 0:
        return Failure(SOURCE, f"{' '.join(argv)}: not started, the deadline had passed", fix)
    done = runner(argv, fix, cwd=repo, env=command.repo_env(), timeout_s=timeout_s)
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
    """data = {rows, ready, read_at, stale, ready_source}; failures go in data["failures"] (Result.failure holds
    the first, for callers that only check one)."""
    now = now or datetime.now(UTC)
    scope = ["-l", f"phase-{phase}", "--exclude-label", "anchor", "-n", "0", "--json"]
    timeout_s = remaining(timeout_s, deadline, clock)  # both reads start now, so they share one budget
    with ThreadPoolExecutor(2) as pool:
        listed = pool.submit(_read, ["bd", "--readonly", "list", "--all", *scope], repo, runner, timeout_s)
        readied = pool.submit(_read, ["bd", "--readonly", "ready", *scope], repo, runner, timeout_s)
    rows, ready = listed.result(), readied.result()
    failures = [value for value in (rows, ready) if isinstance(value, Failure)]
    path = repo / ".atm-bd" / "bead-queues" / f"{root}.beads.json"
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
    }
    return Result(SOURCE, data, failures[0] if failures else None)
