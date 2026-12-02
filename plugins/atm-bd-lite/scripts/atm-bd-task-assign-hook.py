#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["atm-bd-types==0.4.0"]
# ///
"""task.assign: hooks/task-assign.md. One write: the assignee."""

import sys

from atm_bd_types import AssignTransition as Transition
from atm_bd_types import (
    BeadPatch,
    BeadStore,
    ErrorId,
    Hook,
    HookReply,
    HookRequest,
    Refusal,
    Stage,
)
from ownership import OwnedPhase, record_phase, run_hook


def hook(
    req: HookRequest, beads: BeadStore, owner: OwnedPhase, _ancestry=None
) -> HookReply:
    if not req.is_phase_task():
        return HookReply.not_applicable()
    phase = owner.phase
    if isinstance(bead := beads.show(req.task_id), Refusal):
        if bead.id == ErrorId.BEAD_NOT_FOUND:
            return HookReply.not_applicable()
        return HookReply.refused(bead)
    if bead.stage not in (Stage.DEV, Stage.FIX, Stage.QA, Stage.LAND):
        return HookReply.not_applicable()
    if (agent := req.assignee) is None:
        return HookReply.refused(Refusal(ErrorId.REQUEST_INVALID, field="assignee"))
    if req.caller != phase.lead:
        return HookReply.refused(Refusal(ErrorId.ASSIGN_NOT_LEAD, lead=phase.lead))
    if bead.open_blockers:
        return HookReply.refused(
            Refusal(ErrorId.BEAD_NOT_READY, bead=bead.id, ids=bead.open_blockers)
        )

    match Transition.select(bead.status, bead.assignee, agent):
        case Transition.ASSIGN_SAME:  # T-ASSIGN-01
            if bead.phase is None:
                record_phase(owner.repo_root, bead.id, phase.key("root"))
            return HookReply.pass_through()
        case Transition.ASSIGN:  # T-ASSIGN-02
            patch = BeadPatch.assign(bead, agent)
        case Transition.ASSIGN_CLOSED:  # T-ASSIGN-03
            return HookReply.refused(Refusal(ErrorId.BEAD_CLOSED, bead=bead.id))
        case Transition.ASSIGN_NOT_READY:  # T-ASSIGN-04
            return HookReply.refused(
                Refusal(ErrorId.BEAD_NOT_READY, bead=bead.id, status=bead.status.name)
            )

    if (failed := beads.update(patch, actor=req.caller)) is not None:
        return HookReply.refused(failed)
    if bead.phase is None:
        record_phase(owner.repo_root, bead.id, phase.key("root"))
    return HookReply.pass_through()


if __name__ == "__main__":
    print(run_hook(sys.stdin.read(), Hook.TASK_ASSIGN, hook))
