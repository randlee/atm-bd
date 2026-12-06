"""Lite profile cron entry point and its assignment builder (cron-design.html section 3)."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from atm_bd import atm as shared_atm
from atm_bd import cron as shared_cron
from atm_bd import cron_pass
from atm_bd.beads import Cache, CachedBead
from atm_bd_types import (
    Action,
    Assign,
    AssignVars,
    CheckState,
    Params,
    PhaseFacts,
    Refusal,
    Report,
    ReviewTarget,
    Stage,
)
from ownership import OwnedPhase, prepare_assignment, repo_root

CRON_TIMEOUT_MS = 30000

TEMPLATE_BY_STAGE = {
    Stage.DEV: "dev_template",
    Stage.FIX: "dev_template",
    Stage.QA: "qa_template",
    Stage.LAND: "land_template",
}


def _report(kind: str, bead: CachedBead, text: str, queue: str = "config") -> Report:
    return Report(f"lite-cron:{kind}:{bead.id}", queue, bead.id, text)


def decide(
    facts: PhaseFacts,
    params: Params,
    cache_factory: Callable[[str], Cache | Refusal] = Cache.for_phase,
) -> list[Action]:
    cache = cache_factory(facts.phase)
    if isinstance(cache, Refusal):
        return [Report("cron:read", "cache", None, f"{facts.phase}: {cache.message()}")]
    try:
        key = facts.phase_file.key
        limits = shared_atm.read_task_limits(key("team"), facts.phase, Path.cwd())
        build = lambda bead, by_id: _build_assign(bead, by_id, facts, params)
        actions = cron_pass.run(
            cache, facts.tasks, build, limits, key("root"), facts.stack
        )
        if not any(isinstance(action, Assign) for action in actions):
            return actions
        store = _assignment_store(cache, facts.phase)
        cwd = Path.cwd().resolve()
        owner = OwnedPhase(facts.phase_file, facts.phase, repo_root(cwd) or cwd)
        return [
            _prepare_assignment(action, store, owner, facts.phase_file.phase_lead)
            for action in actions
        ]
    finally:
        cache.close_handle()


def _assignment_store(cache, phase):
    from atm_bd.store.cache import CacheStore

    return CacheStore(cache.cache, phase)


def _prepare_assignment(action: Action, store, owner: OwnedPhase, lead: str) -> Action:
    if not isinstance(action, Assign):
        return action
    result = prepare_assignment(store, owner, action.bead_id, action.to, lead)
    if result is True:
        return action
    text = (
        result.message()
        if isinstance(result, Refusal)
        else "not an assignable phase task"
    )
    return Report(f"cron:assign:{action.bead_id}", "cache", action.bead_id, text)


def _build_assign(
    bead: CachedBead,
    by_id: dict[str, CachedBead],
    facts: PhaseFacts,
    params: Params,
) -> Assign | Report | None:
    template_key = TEMPLATE_BY_STAGE.get(bead.stage)
    if template_key is None:
        return None
    template = params.text(template_key)
    if not template:
        return _report("params", bead, f"Missing policy.toml {template_key}.")
    review = None
    layers = facts.stack.stack.layers if facts.stack else []
    dev = by_id.get(bead.checked_bead or "") if bead.stage == Stage.QA else None
    layer = (
        next((item for item in layers if dev and item.branch == dev.branch), None)
        if bead.stage == Stage.QA
        else layers[-1]
        if bead.stage == Stage.LAND and layers
        else None
    )
    if bead.stage in (Stage.QA, Stage.LAND):
        repo = facts.phase_file.key("repo")
        if not repo or not layer or not layer.pr or not layer.branch or not layer.head:
            return _report("review", bead, "Missing repo or layer data.")
        review = ReviewTarget(repo, layer.pr, layer.branch, layer.head)
    if bead.stage == Stage.LAND:
        checks = facts.top_checks
        if checks is None or checks.head != layer.head:
            return None
        if checks.state == CheckState.FAILING:
            return _report("ci", bead, f"Top stack CI failed at {layer.head}.", "ci")
        if checks.state != CheckState.PASSING:
            return None
    return Assign(
        f"assign:{bead.id}",
        bead.assignee or "",
        bead.id,
        template,
        AssignVars(bead.id, facts.phase, facts.phase_file.profile, review),
    )


if __name__ == "__main__":
    timeout_seconds = shared_cron.sync_timeout_from_env(os.environ)
    shared_cron.main(decide, sync_timeout_seconds=timeout_seconds)
