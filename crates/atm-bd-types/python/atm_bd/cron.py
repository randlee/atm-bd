"""Close finished lite parent beads from the cache and assign newly released tasks."""

from __future__ import annotations

import heapq
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from atm_bd_types import (
    Action,
    Assign,
    AssignVars,
    Params,
    PhaseFacts,
    Refusal,
    Report,
    ReviewTarget,
    Stage,
    Status,
)

from atm_bd.beads import Cache, CachedBead

CRON_TIMEOUT_MS = 30000


@dataclass(frozen=True)
class Plan:
    close_ids: tuple[str, ...]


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
    return Plan(tuple(closes))


def _released(beads: Iterable[CachedBead], closed: set[str], released_by: set[str]) -> tuple[str, ...]:
    return tuple(
        sorted(
            bead.id
            for bead in beads
            if bead.status != Status.CLOSED
            and bead.id not in closed
            and any(blocker in released_by for blocker in bead.open_blockers)
            and all(blocker in closed for blocker in bead.open_blockers)
        )
    )


def decide(
    facts: PhaseFacts,
    params: Params,
    cache_factory: Callable[[str], Cache | Refusal] = Cache.for_phase,
) -> list[Action]:
    cache = cache_factory(facts.phase)
    if isinstance(cache, Refusal):
        return [_report("read", facts.phase, cache)]
    try:
        beads = cache.list()
        if isinstance(beads, Refusal):
            return [_report("read", facts.phase, beads)]
        work = plan(beads)
        by_id = {bead.id: bead for bead in beads}
        children: dict[str, list[str]] = {}
        for item in beads:
            if item.parent_id in by_id:
                children.setdefault(item.parent_id, []).append(item.id)
        closed: set[str] = set()
        closed_snapshot = {item.id for item in beads if item.status == Status.CLOSED}
        actions: list[Action] = []
        for bead_id in work.close_ids:
            bead = by_id[bead_id]
            if any(child_id not in closed_snapshot for child_id in children.get(bead_id, ())):
                continue
            if any(blocker not in closed_snapshot for blocker in bead.open_blockers):
                continue
            refusal = cache.close(bead)
            if refusal is not None:
                actions.append(_report(f"close:{bead_id}", facts.phase, refusal, bead_id))
            else:
                closed.add(bead_id)
                closed_snapshot.add(bead_id)
        released = _released(beads, closed | {b.id for b in beads if b.status == Status.CLOSED}, closed)
        if facts.tasks is None:
            return actions
        existing = {task.task_id for task in facts.tasks}
        for bead_id in released:
            if bead_id in existing:
                continue
            actions.extend(_assign(bead_id, by_id[bead_id], by_id, facts, params))
        return actions
    finally:
        cache.close_handle()


def _report(key: str, phase: str, refusal: Refusal, bead_id: str | None = None) -> Report:
    return Report(f"lite-cron:{key}", "cache", bead_id, f"{phase}: {refusal.message()}")


def _assign(
    bead_id: str, bead: CachedBead, by_id: dict[str, CachedBead], facts: PhaseFacts, params: Params
) -> list[Action]:
    if bead.stage in (Stage.DEV, Stage.FIX):
        agent_key, template_key = "dev_agent", "dev_template"
    elif bead.stage == Stage.QA:
        agent_key, template_key = "qa_agent", "qa_template"
    elif bead.stage == Stage.LAND:
        agent_key, template_key = "lead", "land_template"
    else:
        return []
    agent, template = params.text(agent_key), params.text(template_key)
    if not agent or not template:
        return [
            Report(
                f"lite-cron:params:{bead_id}",
                "config",
                bead_id,
                f"policy.toml requires {agent_key} and {template_key}.",
            )
        ]
    review = None
    if bead.stage == Stage.QA:
        dev = by_id.get(bead.checked_bead or "")
        branch = None if dev is None else dev.branch
        layers = [] if facts.stack is None else facts.stack.stack.layers
        layer = next((item for item in layers if branch and item.branch == branch), None)
        repo = facts.phase_file.key("repo")
        if not repo or layer is None or not layer.pr or not layer.branch or not layer.head:
            return [
                Report(
                    f"lite-cron:review:{bead_id}",
                    "config",
                    bead_id,
                    "Missing repo, checked dev bead, or recorded review layer (branch, PR, head).",
                )
            ]
        review = ReviewTarget(repo, layer.pr, layer.branch, layer.head)
    elif bead.stage == Stage.LAND:
        layers = [] if facts.stack is None else facts.stack.stack.layers
        layer = layers[-1] if layers else None
        repo = facts.phase_file.key("repo")
        if not repo or layer is None or not layer.pr or not layer.branch or not layer.head:
            return [
                Report(
                    f"lite-cron:review:{bead_id}",
                    "config",
                    bead_id,
                    "Missing repo or recorded review layer (branch, PR, head).",
                )
            ]
        review = ReviewTarget(repo, layer.pr, layer.branch, layer.head)
    return [
        Assign(
            f"assign:{bead_id}",
            agent,
            bead_id,
            template,
            AssignVars(bead_id, facts.phase, facts.phase_file.profile, review),
        )
    ]
