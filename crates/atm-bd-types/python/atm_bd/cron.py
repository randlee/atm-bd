"""Profile-agnostic cached cron planning, closes, and assignment selection."""

from __future__ import annotations

import heapq
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass
from typing import Protocol, cast

from atm_bd_types import Action, Assign, Refusal, Report, Status, TaskFact, TaskState

from atm_bd.beads import CachedBead

CRON_TIMEOUT_MS = 30000


@dataclass(frozen=True)
class Plan:
    close_ids: tuple[str, ...]
    beads: dict[str, CachedBead]
    children: dict[str, list[str]]


@dataclass(frozen=True)
class AssignContext:
    open_tasks: tuple[TaskFact, ...]
    assigned_beads: tuple[CachedBead, ...]
    agent_roles: Mapping[str, str]


class PassCache(Protocol):
    """Cache operations used by one complete cron pass."""

    def list(self) -> list[CachedBead] | Refusal: ...
    def close(self, bead: CachedBead) -> Refusal | None: ...
    def close_handle(self) -> None: ...


AssignBuilder = Callable[[CachedBead, AssignContext], Assign | Report | None]
AssignGate = Callable[[CachedBead], Report | None]


def plan(beads: Iterable[CachedBead]) -> Plan:
    rows = tuple(beads)
    by_id = {bead.id: bead for bead in rows}
    children: dict[str, list[str]] = {}
    parents: dict[str, str] = {}
    blocked_targets: dict[str, list[str]] = {}
    for bead in rows:
        for blocker in bead.open_blockers:
            blocked_targets.setdefault(blocker, []).append(bead.id)
        if bead.parent_id in by_id:
            children.setdefault(bead.parent_id, []).append(bead.id)
            parents[bead.id] = bead.parent_id

    remaining = {
        parent: sum(by_id[child].status != Status.CLOSED for child in child_ids)
        for parent, child_ids in children.items()
    }
    remaining_blockers = {bead.id: len(bead.open_blockers) for bead in rows if bead.id in children}
    ready = [
        parent
        for parent, count in remaining.items()
        if count == 0 and remaining_blockers[parent] == 0 and by_id[parent].status != Status.CLOSED
    ]
    heapq.heapify(ready)
    closes: list[str] = []
    while ready:
        bead_id = heapq.heappop(ready)
        closes.append(bead_id)
        parent = parents.get(bead_id)
        if parent is not None:
            remaining[parent] -= 1
            if remaining[parent] == 0 and remaining_blockers[parent] == 0 and by_id[parent].status != Status.CLOSED:
                heapq.heappush(ready, parent)
        for target in blocked_targets.get(bead_id, ()):
            if target in remaining_blockers:
                remaining_blockers[target] -= 1
                if remaining_blockers[target] == 0 and remaining[target] == 0 and by_id[target].status != Status.CLOSED:
                    heapq.heappush(ready, target)
    return Plan(tuple(closes), by_id, children)


def close_pass(cache: PassCache, beads: Iterable[CachedBead]) -> tuple[list[Action], set[str]]:
    """Close finished parents bottom-up and return the ids closed successfully."""
    rows = tuple(beads)
    work = plan(rows)
    failed: set[str] = set()
    closed: set[str] = set()
    actions: list[Action] = []
    for bead_id in work.close_ids:
        bead = work.beads[bead_id]
        if any(child_id in failed for child_id in work.children.get(bead_id, ())) or any(
            blocker in failed for blocker in bead.open_blockers
        ):
            failed.add(bead_id)
            continue
        refusal = cache.close(bead)
        if refusal is not None:
            phase = getattr(cache, "phase", None)
            text = refusal.message()
            actions.append(Report(f"cron:close:{bead_id}", "cache", bead_id, f"{phase}: {text}" if phase else text))
            failed.add(bead_id)
        else:
            closed.add(bead_id)
    return actions, closed


def assign_pass(
    cache: PassCache,
    tasks: Iterable[TaskFact] | None,
    build_assign: AssignBuilder,
    *,
    beads: Iterable[CachedBead] | None = None,
    closed_ids: set[str] | None = None,
    uncapped_roles: Collection[str] = (),
    agent_roles: Mapping[str, str] | None = None,
    gate_assign: AssignGate | None = None,
) -> list[Action]:
    """Assign ready work through a profile builder.

    When a close pass already listed the cache, pass its rows and successful
    close ids to avoid another read. Standalone calls list the cache once.
    """
    if beads is None:
        beads = cache.list()
        if isinstance(beads, Refusal):
            phase = getattr(cache, "phase", None)
            text = cast(Refusal, beads).message()
            return [Report("cron:read", "cache", None, f"{phase}: {text}" if phase else text)]
    rows = tuple(beads)
    if tasks is None:
        return []
    tasks = tuple(task for task in tasks if task.state != TaskState.COMPLETE)
    closed_after = {bead.id for bead in rows if bead.status == Status.CLOSED}
    closed_after.update(closed_ids or ())
    tasked_beads = {task.bead_id for task in tasks if task.bead_id is not None}
    ready = [
        bead
        for bead in rows
        if bead.status == Status.OPEN
        and bead.id not in tasked_beads
        and all(blocker in closed_after for blocker in bead.open_blockers)
    ]

    queued: dict[str, int] = {}
    for task in tasks:
        if task.state != TaskState.COMPLETE:
            queued[task.assignee] = queued.get(task.assignee, 0) + 1
    ready.sort(key=lambda bead: (bead.assignee or "", bead.priority, bead.id))
    actions: list[Action] = []
    assigned_beads: list[CachedBead] = []
    roles = agent_roles or {}
    for bead in ready:
        if gate_assign is not None:
            held = gate_assign(bead)
            if held is not None:
                actions.append(held)
                continue
        if not bead.assignee:
            context = AssignContext(tasks, tuple(assigned_beads), roles)
            if build_assign(bead, context) is not None:
                actions.append(Report(f"cron:params:{bead.id}", "config", bead.id, "bead has no assignee"))
            continue
        agent = bead.assignee
        if roles.get(agent) not in uncapped_roles and queued.get(agent, 0) >= 2:
            continue
        context = AssignContext(tasks, tuple(assigned_beads), roles)
        action = build_assign(bead, context)
        if action is None:
            continue
        if isinstance(action, Assign) and action.to != bead.assignee:
            actions.append(
                Report(
                    f"cron:assign-mismatch:{bead.id}",
                    "config",
                    bead.id,
                    f"builder assigned {action.to}, but bead assignee is {bead.assignee}",
                )
            )
            continue
        actions.append(action)
        if isinstance(action, Assign):
            queued[agent] = queued.get(agent, 0) + 1
            assigned_beads.append(bead)
    return actions
