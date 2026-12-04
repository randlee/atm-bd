"""Lite profile cron entry point and its assignment builder."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

from atm_bd import cron as shared_cron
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

CRON_TIMEOUT_MS = shared_cron.CRON_TIMEOUT_MS
plan = shared_cron.plan
close_pass = shared_cron.close_pass
assign_pass = shared_cron.assign_pass

TEMPLATE_BY_STAGE = {
    Stage.DEV: "dev_template",
    Stage.FIX: "dev_template",
    Stage.QA: "qa_template",
    Stage.LAND: "land_template",
}

GATED_KINDS = frozenset({"dev", "fix", "qa"})
# REQ-ABD-0034: qa is Lite's uncapped roster role.
UNCAPPED_ROLES = frozenset({"qa"})


def decide(
    facts: PhaseFacts,
    params: Params,
    cache_factory: Callable[[str], Cache | Refusal] = Cache.for_phase,
) -> list[Action]:
    cache = cache_factory(facts.phase)
    if isinstance(cache, Refusal):
        return [Report("cron:read", "cache", None, cache.message())]
    try:
        beads = cache.list()
        if isinstance(beads, Refusal):
            return [Report("cron:read", "cache", None, beads.message())]
        close_actions, closed_ids = shared_cron.close_pass(cache, beads)
        by_id = {bead.id: bead for bead in beads}
        assignment_actions = shared_cron.assign_pass(
            cache,
            facts.tasks,
            lambda bead: _build_assign(bead, by_id, facts, params),
            beads=beads,
            closed_ids=closed_ids,
            uncapped_roles=UNCAPPED_ROLES,
        )
        return [*close_actions, *assignment_actions]
    finally:
        cache.close_handle()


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
        AssignVars(bead.id, facts.phase, facts.phase_file.profile, review),
    )
