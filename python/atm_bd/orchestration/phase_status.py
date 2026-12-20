"""What state a phase is in when its root is not among the open phase rows, for `atm-bd queues`."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from . import command
from .queues import QueueFailure, _array, run_json
from .result import CommandFailed, Err


def _failure(source: str, error: str, fix: str) -> dict[str, str]:
    return {"source": source, "error": error, "fix": fix}


def _show(root: str, repo: Path, runner) -> dict[str, Any] | None:
    """The root row, or None when bd reports it not found; any other failure raises QueueFailure."""
    argv = ["bd", "--readonly", "show", root, "--json"]
    result = runner(argv, f"repair the source and retry `{' '.join(argv)}`", cwd=repo, env=command.repo_env())
    if isinstance(result, Err) and isinstance(result.error, CommandFailed) and "not found" in result.error.stderr:
        return None
    rows = _array(run_json(argv, cwd=repo, runner=lambda *a, **k: result), "bd show")
    return rows[0] if rows else None


def cron_state(phase: str, repo: Path, runner=command.run) -> tuple[str, list[dict[str, str]]]:
    """'running' when any schedule of the phase or its `<phase>-queues` key is active, else 'stopped'."""
    rows: list[dict[str, Any]] = []
    for key in (phase, f"{phase}-queues"):
        try:
            rows += _array(run_json(["atm", "cron", "list", "--phase", key, "--json"], cwd=repo, runner=runner), "atm cron list")
        except QueueFailure as error:
            return "unknown", [_failure("atm cron list", str(error), "check `atm cron list --phase <x> --json` and retry")]
    return ("running" if any(row.get("active") for row in rows) else "stopped"), []


def read(root: str, phase: str, repo: Path, open_rows: list[dict] | None, runner=command.run) -> dict[str, Any]:
    label = f"phase-{phase}"
    status: dict[str, Any] = {"root": root, "phase": phase, "root_state": "unknown", "failures": []}
    try:
        row = _show(root, repo, runner)
    except QueueFailure as error:
        status["failures"].append(_failure("bd show", str(error), f"repair the beads database and retry `bd show {root}`"))
        return status
    if row is None:
        status["root_state"] = "missing"
        return status
    if row.get("status") != "closed":
        status["root_state"] = "unlabeled" if label not in (row.get("labels") or []) else "open"
        return status
    status |= {"root_state": "closed", "closed_at": row.get("closed_at"), "title": row.get("title"),
               "close_reason": row.get("close_reason")}
    status["open"] = [r["id"] for r in open_rows or [] if r.get("id") != root]
    try:
        closed = _array(run_json(["bd", "--readonly", "list", "-l", label, "--status", "closed", "--exclude-label",
                                  "anchor", "-n", "0", "--json"], cwd=repo, runner=runner), "bd list --status closed")
    except QueueFailure as error:
        status["failures"].append(_failure("bd list", str(error), f"repair the beads database and retry for {label}"))
        closed = []
    beads = [r for r in closed if r.get("id") != root]
    # bd records a cancellation as status closed with a close reason starting "cancelled".
    cancelled = sum(str(r.get("close_reason") or "").lower().startswith("cancel") for r in beads)
    status["counts"] = {"sprints": sum("stage:sprint" in (r.get("labels") or []) for r in beads),
                        "closed": len(beads) - cancelled, "cancelled": cancelled,
                        "findings": sum("stage:finding" in (r.get("labels") or []) for r in beads)}
    status["cron"], failures = cron_state(phase, repo, runner)
    status["failures"] += failures
    return status


def stopped_line(phase: str) -> str:
    return f"phase {phase} is stopped: nothing will be dispatched; atm-bd start --phase {phase}"


def render(status: dict[str, Any]) -> tuple[str, int]:
    phase, root, state = status["phase"], status["root"], status["root_state"]
    failures = [f"{f['source']}: {f['error']} -> {f['fix']}" for f in status["failures"]]
    if state == "missing":
        return f"phase {phase} has no root bead {root}: pour it, or restore it if it was removed", 2
    if state == "unlabeled":
        return f"root {root} lacks label phase-{phase}: run bd update {root} --add-label phase-{phase}", 2
    if state != "closed":
        return "\n".join(failures or [f"phase {phase}: root {root} is {state}"]), 2
    c = status.get("counts") or {}
    lines = [f"phase {phase} is closed (closed {status['closed_at']})", f"title: {status['title']}",
             f"close reason: {status['close_reason']}",
             (f"sprints done {c.get('sprints', '?')}; beads closed {c.get('closed', '?')}, cancelled "
             f"{c.get('cancelled', '?')}; findings {c.get('findings', '?')}"),
             f"still open: {', '.join(status['open']) or 'none'}"]
    if status.get("cron") == "running":
        lines.append(f"hooks/cron still active: atm-bd stop --phase {phase}")
    return "\n".join(lines + failures), 2 if failures else 0
