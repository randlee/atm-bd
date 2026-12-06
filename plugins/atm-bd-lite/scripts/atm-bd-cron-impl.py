"""Lite profile cron entry point and its assignment builder (cron-design.html section 3)."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import cast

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
        actions = cron_pass.run(cache, facts.tasks, build, limits, key("root"))
        if not any(isinstance(action, Assign) for action in actions):
            return actions
        store = _assignment_store(cache, facts.phase)
        cwd = Path.cwd().resolve()
        owner = OwnedPhase(facts.phase_file, facts.phase, repo_root(cwd) or cwd)
        lead = facts.phase_file.phase_lead
        prepared = []
        for action in actions:
            if isinstance(action, Assign):
                result = prepare_assignment(
                    store, owner, action.bead_id, action.to, lead
                )
                if result is not True:
                    text = (
                        result.message()
                        if isinstance(result, Refusal)
                        else "bead is not an assignable phase task"
                    )
                    action = Report(
                        f"cron:assign:{action.bead_id}", "cache", action.bead_id, text
                    )
            prepared.append(action)
        return prepared
    finally:
        cache.close_handle()


def _assignment_store(cache, phase):
    from atm_bd.store.cache import CacheStore

    return CacheStore(cache.cache, phase)


def _build_assign(
    bead: CachedBead,
    by_id: dict[str, CachedBead],
    facts: PhaseFacts,
    params: Params,
) -> Assign | Report | None:
    template_key = TEMPLATE_BY_STAGE.get(bead.stage)
    if template_key is None:
        return None
    if not bead.assignee:
        # The shared pass emits the canonical cron:params report for this bead.
        return Report("cron:params", "config", bead.id, "bead has no assignee")
    template = params.text(template_key)
    if not template:
        return Report(
            f"lite-cron:params:{bead.id}",
            "config",
            bead.id,
            f"policy.toml {template_key} is required.",
        )
    stack = getattr(facts, "stack", None)
    base_commit = stack.stack.layers[-1].head if stack is not None and stack.stack.layers else bead.base_commit
    if not bead.worktree or not base_commit:
        return Report(
            f"lite-cron:params:{bead.id}",
            "config",
            bead.id,
            "bead metadata must include worktree and base_commit",
        )
    review = None
    layer = None
    layers = (
        []
        if bead.stage not in (Stage.QA, Stage.LAND) or facts.stack is None
        else facts.stack.stack.layers
    )
    if bead.stage == Stage.QA:
        dev = by_id.get(bead.checked_bead or "")
        branch = None if dev is None else dev.branch
        layer = next(
            (item for item in layers if branch and item.branch == branch), None
        )
    elif bead.stage == Stage.LAND:
        layer = layers[-1] if layers else None
    if bead.stage in (Stage.QA, Stage.LAND):
        repo = facts.phase_file.key("repo")
        if (
            not repo
            or layer is None
            or not layer.pr
            or not layer.branch
            or not layer.head
        ):
            return Report(
                f"lite-cron:review:{bead.id}",
                "config",
                bead.id,
                "Missing repo or recorded review layer (branch, PR, head).",
            )
        review = ReviewTarget(repo, layer.pr, layer.branch, layer.head)
    if bead.stage == Stage.LAND:
        checks = facts.top_checks
        if checks is None or checks.head != layer.head:
            return None
        if checks.state == CheckState.FAILING:
            return Report(
                f"lite-cron:ci:{bead.id}",
                "ci",
                bead.id,
                f"Top {layer.head} CI failing; fix on the stack top.",
            )
        if checks.state != CheckState.PASSING:
            return None
    return Assign(
        f"assign:{bead.id}",
        cast(str, bead.assignee),
        bead.id,
        template,
        AssignVars(
            bead.id,
            facts.phase,
            facts.phase_file.profile,
            bead.worktree,
            base_commit,
            review,
        ),
    )


if __name__ == "__main__":
    # Test-only override: the cron daemon clears this variable and uses the default 4s timeout.
    timeout_seconds = shared_cron.sync_timeout_from_env(os.environ)
    shared_cron.main(decide, sync_timeout_seconds=timeout_seconds)
