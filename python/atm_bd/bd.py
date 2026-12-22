"""Scoped Beads operations and their shared command runner."""

import json
import shlex
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from atm_bd_types import ErrorId, Refusal, Status

from . import command
from .command import Err, Timeout
from .cron_errors import CronFailure


class BdError(CronFailure, ValueError):
    """A Beads command failed or returned invalid JSON."""

    def __init__(self, message: str) -> None:
        super().__init__(Refusal(ErrorId.PHASE_BEADS_INVALID), formatted=message)


class Bd:
    def __init__(
        self,
        cwd: Path | None = None,
        *,
        timeout: float | None = None,
        deadline: float | None = None,
        runner: Callable[..., Any] | None = None,
    ) -> None:
        self.cwd, self.timeout, self.deadline = cwd, timeout, deadline
        self.runner = runner or command.run_result

    def run(self, args: list[str], *, raw: bool = False) -> Any:
        cmd = ["bd", *args]
        line = shlex.join(cmd)
        # Owner 12-20 ("option" changes): Bd runs on command.run_result; the error text keeps its old wording.
        done = command.run_by(self.deadline, cmd, "", runner=self.runner, timeout_s=self.timeout, cwd=self.cwd)
        if isinstance(done, Err):
            error = done.error
            reason = (
                f"Command '{cmd}' timed out after {error.seconds} seconds"
                if isinstance(error, Timeout)
                else error.stderr or "command failed"
            )
        else:
            try:
                return done.value.stdout.strip() if raw else json.loads(done.value.stdout.strip() or "[]")
            except ValueError as decode:
                reason = str(decode)
        raise BdError(
            f"bd command failed: {line}: {reason}. Run `{line}` in the repo; check bd is on PATH and the phase beads db opens."
        )

    # REQ-ABD-0099: phase filter (-l phase-<x>); ids, show and history below carry bead filters
    def phase(self, phase: str, *, include_closed: bool = False) -> list[dict[str, Any]]:
        args = ["--readonly", "list", "-l", f"phase-{phase}", "--exclude-label", "anchor"]
        rows = self.run([*args, *(["--all"] if include_closed else []), "-n", "0", "--json"])
        if include_closed:
            if not isinstance(rows, list) or any(not isinstance(row, dict) or not row.get("id") for row in rows):
                raise BdError("bd list returned invalid rows; run bd doctor and retry")
            from .collectors import bd as collector

            path = collector.cache_path(self.cwd or Path.cwd(), phase)
            cleared = (collector.cached(path) or {}).get("cleared", [])
            failure = collector._write(path, rows, cleared, datetime.now(UTC).isoformat(timespec="seconds"))
            if failure:
                raise BdError(f"{failure.error}. {failure.fix}")
        return rows

    def plan_beads(self, phase: str, initial: list[dict] | None = None, root: str = "") -> list[dict]:
        """Read phase beads and the specific external IDs referenced by the plan."""
        rows = list(initial) if initial is not None else self.phase(phase, include_closed=True)
        if any(not isinstance(row, dict) for row in rows):
            raise ValueError("bd list did not return an array of beads")
        known = {row["id"] for row in rows if isinstance(row.get("id"), str)}
        referenced = {dep.get("depends_on_id") or dep.get("id") for row in rows for dep in row.get("dependencies", [])}
        referenced.update(row.get("parent") for row in rows)
        referenced.update((root, f"{root}.stack") if root else ())
        missing = sorted(value for value in referenced if isinstance(value, str) and value and value not in known)
        return rows + self.ids(missing) if missing else rows

    def ids(self, ids: list[str]) -> list[dict[str, Any]]:
        statuses = ",".join(status.as_str() for status in vars(Status).values() if isinstance(status, Status))
        return self.run(["list", "--id", ",".join(ids), "--status", statuses, "-n", "0", "--json"])

    def show(self, ids: list[str]) -> list[dict[str, Any]]:
        return self.run(["show", *ids, "--json"])

    def ready(self, phase: str) -> list[dict[str, Any]]:
        return self.run(["ready", "-l", f"phase-{phase}", "--exclude-label", "anchor", "-n", "0", "--json"])

    def close(self, ident: str) -> Any:
        return self.run(["close", ident, "--reason", "children closed", "--json"])

    def prefix(self) -> str:
        return self.run(["config", "get", "issue_prefix"], raw=True)

    def doctor(self) -> Any:
        return self.run(["doctor", "--json"])

    def history(self, ids: list[str]) -> list[dict[str, Any]]:
        # Upstream batch history: https://github.com/gastownhall/beads/issues/8791
        quoted = ",".join("'" + ident.replace("'", "''") + "'" for ident in ids)
        query = (
            "select id,status,assignee,min(commit_date) f,max(commit_date) l from dolt_history_issues "
            f"where id in ({quoted}) group by id,status,assignee"
        )
        return self.run(["sql", query, "--json"])


def apply_status_history(beads: dict[str, dict[str, Any]], history: list[dict[str, Any]]) -> None:
    """Apply grouped status intervals to their phase beads, as in hexide's report."""
    for bead in beads.values():
        bead["history"] = []
    for row in history:
        if row.get("id") in beads:
            beads[row["id"]]["history"].append(row)
    for bead in beads.values():
        entries = bead["history"]
        starts = [row["f"] for row in entries if row.get("status") == "in_progress" and row.get("f")]
        bead["started_at"] = bead.get("started_at") or (min(starts) if starts else None)
        bead["assignee"] = bead.get("assignee") or next(
            (row["assignee"] for row in entries if row.get("assignee")), None
        )


def blocked_hours(beads: dict[str, dict[str, Any]], sprint: str) -> float:
    total = 0.0
    for bead in beads.values():
        parent, seen = bead.get("parent"), set()
        while parent and parent != sprint and parent in beads and parent not in seen:
            seen.add(parent)
            parent = beads[parent].get("parent")
        if parent == sprint:
            for row in bead.get("history", []):
                if row.get("status") == "blocked" and row.get("f") and row.get("l"):
                    total += (
                        datetime.fromisoformat(row["l"]) - datetime.fromisoformat(row["f"])
                    ).total_seconds() / 3600
    return total
