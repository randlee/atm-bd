"""The shared base cron pass (cron-design.html section 2): one list, close pass, assign pass."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from typing import Protocol

from atm_bd_types import Action, Assign, AssignVars, Refusal, Report, StackFact, Stage, Status, TaskFact, TaskState

from .beads import CachedBead

# An agent's queue: ASSIGNED + ACTIVE tasks up to this many times its roster task limit (default limit 1).
QUEUE_MULTIPLIER = 2
Builder = Callable[[CachedBead, dict[str, CachedBead]], Assign | Report | None]


class PassCache(Protocol):
    def list(self) -> list[CachedBead] | Refusal: ...
    def close(self, bead: CachedBead) -> Refusal | None: ...


def run(
    cache: PassCache,
    tasks: Iterable[TaskFact],
    build: Builder,
    limits: Mapping[str, int] | None = None,
    root: str | None = None,
    stack: StackFact | None = None,
) -> list[Action]:
    """Close ready containers, then return actions for ready beads under root."""
    rows = cache.list()
    if isinstance(rows, Refusal):
        return [Report("cron:read", "cache", None, rows.message())]
    by_id = {row.id: row for row in rows}
    in_phase = (row for row in rows if root is None or row.id == root or _under(row, root, by_id))
    rows = sorted(in_phase, key=lambda row: (row.priority, row.id))  # the cache's list is unsorted
    closed = {row.id for row in rows if row.status == Status.CLOSED}
    ready = lambda bead: all(blocker in closed for blocker in bead.open_blockers)
    _close_pass(cache, rows, closed, ready)
    open_tasks = [task for task in tasks if task.state != TaskState.COMPLETE]
    held = Counter(task.assignee for task in open_tasks)
    tasked = {task.bead_id for task in open_tasks}
    actions: list[Action] = []
    for bead in rows:
        if bead.status != Status.OPEN or bead.id in closed or bead.id in tasked or not ready(bead):
            continue
        if bead.assignee and held[bead.assignee] >= QUEUE_MULTIPLIER * (limits or {}).get(bead.assignee, 1):
            continue
        action = build(bead, by_id)
        if action is None:
            continue
        if not bead.assignee:
            action = Report(f"cron:params:{bead.id}", "config", bead.id, "bead has no assignee")
        elif isinstance(action, Assign):
            base = stack.stack.layers[-1].head if stack and stack.stack.layers else bead.base_commit
            if not bead.worktree or not base:
                action = Report(
                    f"cron:params:{bead.id}", "config", bead.id, "bead metadata must include worktree and base_commit"
                )
            else:
                vars = action.vars
                action = Assign(
                    action.key,
                    action.to,
                    action.bead_id,
                    action.template,
                    AssignVars(vars.task_id, vars.phase, vars.profile, vars.review, bead.worktree, base),
                )
                held[bead.assignee] += 1
        actions.append(action)
    return actions


def _under(row: CachedBead, root: str, by_id: dict[str, CachedBead]) -> bool:
    seen: set[str] = set()
    while row.parent_id and row.parent_id not in seen:
        if row.parent_id == root:
            return True
        seen.add(row.id)
        if (parent := by_id.get(row.parent_id)) is None:
            return False
        row = parent
    return False


def _close_pass(
    cache: PassCache, rows: list[CachedBead], closed: set[str], ready: Callable[[CachedBead], bool]
) -> None:
    """Close every ready, unassigned container (no stage) whose children are all closed, bottom-up; add each to `closed`."""
    by_id = {row.id: row for row in rows}
    children: dict[str, list[str]] = {}
    for row in rows:
        if row.parent_id in by_id:
            children.setdefault(row.parent_id, []).append(row.id)
    failed: set[str] = set()
    progress = True
    while progress:  # a parent whose last child closed in this run closes in this run
        progress = False
        for parent in sorted(children):
            if parent in closed or parent in failed or any(child not in closed for child in children[parent]):
                continue
            if by_id[parent].assignee or by_id[parent].stage != Stage.OTHER or not ready(by_id[parent]):
                continue  # a parent with an assignee, or of a stage that carries a task, is left to its worker
            if cache.close(by_id[parent]) is None:
                closed.add(parent)
                progress = True
            else:
                failed.add(parent)
