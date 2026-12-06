"""The shared base cron pass (cron-design.html section 2): one list, close pass, assign pass."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Collection, Iterable
from typing import Protocol

from atm_bd_types import Action, Assign, Refusal, Report, Status, TaskFact, TaskState

from .beads import CachedBead

CAP = 2  # no new assignment to an agent holding this many ASSIGNED + ACTIVE tasks
Builder = Callable[[CachedBead, dict[str, CachedBead]], Assign | Report | None]


class PassCache(Protocol):
    def list(self) -> list[CachedBead] | Refusal: ...
    def close(self, bead: CachedBead) -> Refusal | None: ...


def run(cache: PassCache, tasks: Iterable[TaskFact], build: Builder, uncapped: Collection[str] = ()) -> list[Action]:
    """One tick's decisions: closes go to the cache, assignments and reports are returned.

    `uncapped` names agents the cap skips (REQ-ABD-0034, open with Rand).
    """
    rows = cache.list()
    if isinstance(rows, Refusal):
        return [Report("cron:read", "cache", None, rows.message())]
    closed = _close_pass(cache, rows)
    open_tasks = [task for task in tasks if task.state != TaskState.COMPLETE]
    held = Counter(task.assignee for task in open_tasks)
    tasked = {task.bead_id for task in open_tasks}
    by_id = {row.id: row for row in rows}
    actions: list[Action] = []
    for bead in sorted(rows, key=lambda row: (row.priority, row.id)):
        blocked = any(blocker not in closed for blocker in bead.open_blockers)
        if bead.status != Status.OPEN or bead.id in closed or bead.id in tasked or blocked:
            continue
        if bead.assignee and bead.assignee not in uncapped and held[bead.assignee] >= CAP:
            continue
        action = build(bead, by_id)
        if action is None:
            continue
        if not bead.assignee:
            action = Report(f"cron:params:{bead.id}", "config", bead.id, "bead has no assignee")
        elif isinstance(action, Assign):
            held[bead.assignee] += 1
        actions.append(action)
    return actions


def _close_pass(cache: PassCache, rows: list[CachedBead]) -> set[str]:
    """Close every parent with no open child, bottom-up; return every closed id."""
    by_id = {row.id: row for row in rows}
    children: dict[str, list[str]] = {}
    for row in rows:
        if row.parent_id in by_id:
            children.setdefault(row.parent_id, []).append(row.id)
    closed = {row.id for row in rows if row.status == Status.CLOSED}
    failed: set[str] = set()
    progress = True
    while progress:  # a parent whose last child closed in this run closes in this run
        progress = False
        for parent in sorted(children):
            if parent in closed or parent in failed or any(child not in closed for child in children[parent]):
                continue
            if cache.close(by_id[parent]) is None:
                closed.add(parent)
                progress = True
            else:
                failed.add(parent)
    return closed
