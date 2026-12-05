"""Lite profile cron entry point and its assignment builder."""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import cast

from atm_bd import atm as shared_atm
from atm_bd import cron as shared_cron
from atm_bd import git as shared_git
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
from landing import landed_pass
from ownership import OwnedPhase, prepare_assignment, repo_root

CRON_TIMEOUT_MS = 30000
plan = shared_cron.plan
close_pass = shared_cron.close_pass
assign_pass = shared_cron.assign_pass

TEMPLATE_BY_STAGE = {
    Stage.DEV: "dev_template",
    Stage.FIX: "dev_template",
    Stage.QA: "qa_template",
    Stage.LAND: "land_template",
}

# Pending abd-hat: Lite has no gated kinds until the dev branch lifecycle is wired.
GATED_KINDS = frozenset()
# REQ-ABD-0034: qa is Lite's uncapped roster role.
UNCAPPED_ROLES = frozenset({"qa"})


def decide(
    facts: PhaseFacts,
    params: Params,
    cache_factory: Callable[[str], Cache | Refusal] = Cache.for_phase,
) -> list[Action]:
    cache = cache_factory(facts.phase)
    if isinstance(cache, Refusal):
        return [Report("cron:read", "cache", None, f"{facts.phase}: {cache.message()}")]
    try:
        scoped = getattr(facts, "beads", None)
        if scoped is None and isinstance(facts, PhaseFacts):
            return [
                Report(
                    "cron:read",
                    "cache",
                    None,
                    "Phase bead scope is unavailable; retry the tick.",
                )
            ]
        ids = {bead.id for bead in scoped} if scoped is not None else None
        scoped_reader = getattr(cache, "list_scoped", None)
        beads = (
            scoped_reader(ids)
            if ids is not None and scoped_reader is not None
            else cache.list()
        )
        if isinstance(beads, Refusal):
            return [
                Report("cron:read", "cache", None, f"{facts.phase}: {beads.message()}")
            ]
        if ids is not None:
            beads = [
                replace(
                    bead,
                    open_blockers=tuple(
                        value for value in bead.open_blockers if value in ids
                    ),
                    checked_bead=bead.checked_bead
                    if bead.checked_bead in ids
                    else None,
                )
                for bead in beads
                if bead.id in ids
            ]
        elif isinstance(facts, PhaseFacts):
            return [
                Report(
                    "cron:read",
                    "cache",
                    None,
                    "Phase bead scope is unavailable; retry the tick.",
                )
            ]
        stacks = frozenset(bead.id for bead in beads if bead.stage == Stage.STACK)
        close_actions, closed_ids = shared_cron.close_pass(
            cache, beads, protected_ids=stacks
        )
        landed_actions, landed_ids = landed_pass(
            cache, beads, facts, closed_ids, Path.cwd()
        )
        close_actions.extend(landed_actions)
        closed_ids.update(landed_ids)
        by_id = {bead.id: bead for bead in beads}
        phase_key = getattr(facts.phase_file, "key", None)
        team = phase_key("team") if phase_key is not None else None
        roles = shared_atm.read_team_roles(team, facts.phase, Path.cwd())
        if isinstance(roles, Refusal):
            return [
                *close_actions,
                Report("cron:roster", "atm", None, f"{facts.phase}: {roles.message()}"),
            ]

        repo_value = phase_key("repo") if phase_key is not None else None
        repo = (
            Path(repo_value).expanduser().resolve()
            if repo_value
            else Path.cwd().resolve()
        )
        check_dispatch_gate = _dispatch_gate_factory(facts, by_id, phase_key, repo)

        assignment_actions = shared_cron.assign_pass(
            cache,
            facts.tasks,
            lambda bead, _context: _build_assign(bead, by_id, facts, params, _context),
            beads=beads,
            closed_ids=closed_ids,
            uncapped_roles=UNCAPPED_ROLES,
            agent_roles=roles,
            gate_assign=check_dispatch_gate,
        )
        prepared = []
        store = (
            _assignment_store(cache, facts.phase)
            if any(isinstance(a, Assign) for a in assignment_actions)
            else None
        )
        cwd = Path.cwd().resolve()
        owner = OwnedPhase(facts.phase_file, facts.phase, repo_root(cwd) or cwd)
        for action in assignment_actions:
            if isinstance(action, Assign):
                result = prepare_assignment(
                    store, owner, action.bead_id, action.to, facts.phase_file.phase_lead
                )
                if result is not True:
                    text = (
                        result.message()
                        if isinstance(result, Refusal)
                        else "bead is not an assignable phase task"
                    )
                    prepared.append(
                        Report(
                            f"cron:assign:{action.bead_id}",
                            "cache",
                            action.bead_id,
                            text,
                        )
                    )
                    continue
            prepared.append(action)
        return [*close_actions, *prepared]
    finally:
        cache.close_handle()


def _assignment_store(cache, phase):
    from atm_bd.store.cache import CacheStore

    return CacheStore(cache.cache, phase)


def _dispatch_gate_factory(facts, by_id, phase_key, repo):
    gate_loaded, gate_rows = False, None
    gate_error: Refusal | None = None

    def check_dispatch_gate(bead: CachedBead) -> Report | None:
        nonlocal gate_loaded, gate_rows, gate_error
        if bead.stage.as_str() not in GATED_KINDS:
            return None
        target = (
            phase_key("integration_branch") if phase_key is not None else None
        ) or (
            getattr(facts.stack, "trunk", None)
            if getattr(facts, "stack", None) is not None
            else None
        )
        if not bead.branch:
            gate_facts = shared_git.dispatch_gate_facts(
                repo,
                "",
                target or "<target>",
                bead.base or "",
                (),
                phase=facts.phase,
            )
            if isinstance(gate_facts, Refusal):
                return Report(
                    f"dispatch-gate:{bead.id}:{getattr(facts, 'now', 0)}",
                    "git",
                    bead.id,
                    f"{facts.phase}: {cast(Refusal, gate_facts).message()}",
                )
            return shared_git.dispatch_gate_report(
                gate_facts,
                bead_kind=bead.stage.as_str(),
                gated_kinds=GATED_KINDS,
                bead_id=bead.id,
                phase=facts.phase,
                wave=_wave_label(bead, by_id),
                target=target or "<target>",
                phase_lead=facts.phase_file.phase_lead,
                tick=getattr(facts, "now", 0),
                branch="",
                base=bead.base or "",
                assignee=bead.assignee,
            )
        if not gate_loaded:
            gate_loaded = True
            gate_error = shared_git.dispatch_gate_fetch(repo, phase=facts.phase)
            if gate_error is None:
                rows = shared_git.dispatch_gate_worktrees(repo, phase=facts.phase)
                if isinstance(rows, Refusal):
                    gate_error = rows
                else:
                    gate_rows = rows
        if gate_error is not None:
            return Report(
                f"dispatch-gate:{bead.id}:{getattr(facts, 'now', 0)}",
                "git",
                bead.id,
                f"{facts.phase}: {gate_error.message()}",
            )
        if not target:
            return Report(
                f"cron:params:{bead.id}",
                "config",
                bead.id,
                f"{facts.phase}: PHASE_CONFIG_INVALID: integration_branch is required; set top-level integration_branch in the phase file and retry.",
            )
        gate_facts = shared_git.dispatch_gate_facts(
            repo,
            bead.branch or "",
            target,
            bead.base or "",
            gate_rows or (),
            phase=facts.phase,
        )
        if isinstance(gate_facts, Refusal):
            return Report(
                f"dispatch-gate:{bead.id}:{getattr(facts, 'now', 0)}",
                "git",
                bead.id,
                f"{facts.phase}: {cast(Refusal, gate_facts).message()}",
            )
        wave = _wave_label(bead, by_id)
        return shared_git.dispatch_gate_report(
            gate_facts,
            bead_kind=bead.stage.as_str(),
            gated_kinds=GATED_KINDS,
            bead_id=bead.id,
            phase=facts.phase,
            wave=wave,
            target=target,
            phase_lead=facts.phase_file.phase_lead,
            tick=getattr(facts, "now", 0),
            branch=bead.branch or "",
            base=bead.base or "",
            assignee=bead.assignee,
        )

    return check_dispatch_gate


def _wave_label(bead: CachedBead, by_id: dict[str, CachedBead]) -> str:
    current = bead
    while current.parent_id:
        parent = by_id.get(current.parent_id)
        if parent is None:
            break
        if "sprint" in parent.title.casefold():
            match = re.search(r"\d+", parent.title)
            if match:
                return match.group()
            return parent.id
        current = parent
    return "unknown"


def _build_assign(
    bead: CachedBead,
    by_id: dict[str, CachedBead],
    facts: PhaseFacts,
    params: Params,
    context: shared_cron.AssignContext,
) -> Assign | Report | None:
    del context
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


if __name__ == "__main__":
    # Test-only override: the cron daemon clears this variable and uses the default 4s timeout.
    timeout_seconds = shared_cron.sync_timeout_from_env(os.environ)
    shared_cron.main(decide, sync_timeout_seconds=timeout_seconds)
