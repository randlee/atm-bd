"""Bounded, scoped bead queries shared with profiles."""

from collections.abc import Callable
from datetime import datetime
from typing import Any, TypeVar

T = TypeVar("T")


def list_phase_beads(phase: str, run: Callable[[list[str]], T], *, include_closed: bool = False) -> T:
    args = ["--readonly", "list", "-l", f"phase-{phase}", "--exclude-label", "anchor"]
    return run([*args, *(["--all"] if include_closed else []), "-n", "0", "--json"])


def list_beads_by_id(ids: list[str], run: Callable[[list[str]], T]) -> T:
    return run(
        ["list", "--id", ",".join(ids), "--status", "open,in_progress,blocked,deferred,closed", "-n", "0", "--json"]
    )


def list_children(parent: str, run: Callable[[list[str]], T]) -> T:
    return run(["list", "--parent", parent, "--all", "-n", "0", "--json"])


def show_beads(ids: list[str], run: Callable[[list[str]], T]) -> T:
    return run(["show", *ids, "--json"])


def ready_beads(phase: str, run: Callable[[list[str]], T]) -> T:
    return run(["ready", "-l", f"phase-{phase}", "--exclude-label", "anchor", "-n", "0", "--json"])


def close_bead(ident: str, run: Callable[[list[str]], T]) -> T:
    return run(["close", ident, "--reason", "children closed", "--json"])


def issue_prefix(run: Callable[[list[str]], T]) -> T:
    return run(["config", "get", "issue_prefix"])


def doctor(run: Callable[[list[str]], T]) -> T:
    return run(["doctor", "--json"])


def status_history(ids: list[str], run: Callable[[list[str]], T]) -> T:
    # Upstream batch history: https://github.com/gastownhall/beads/issues/8791
    quoted = ",".join("'" + ident.replace("'", "''") + "'" for ident in ids)
    query = (
        "select id,status,assignee,min(commit_date) f,max(commit_date) l from dolt_history_issues "
        f"where id in ({quoted}) group by id,status,assignee"
    )
    return run(["sql", query, "--json"])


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
