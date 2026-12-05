#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["atm-bd-types==0.4.0"]
# ///
"""task.start: diagrams/task-start.d2. One write: in_progress. Does not read the ledger."""

TIMEOUT_MS = 2500

import sys

from atm_bd_bootstrap import ensure_atm_bd

if __name__ == "__main__" and not ensure_atm_bd(hook=True):
    raise SystemExit(0)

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
from atm_bd_types import StartTransition as Transition
from ownership import OwnedPhase, run_hook


def hook(req: HookRequest, beads: BeadStore, owner: OwnedPhase) -> HookReply:
    if not req.is_phase_task():
        return HookReply.not_applicable()
    if isinstance(bead := beads.show(req.task_id), Refusal):
        if bead.id == ErrorId.BEAD_NOT_FOUND:
            return HookReply.not_applicable()
        return HookReply.refused(bead)
    if bead.stage not in (Stage.DEV, Stage.FIX, Stage.QA, Stage.LAND):
        return HookReply.not_applicable()
    if bead.assignee != req.caller:
        return HookReply.refused(
            Refusal(ErrorId.TASK_NOT_ASSIGNEE, bead=bead.id, agent=bead.assignee or "")
        )
    if bead.open_blockers:
        return HookReply.refused(
            Refusal(ErrorId.BEAD_NOT_READY, bead=bead.id, ids=bead.open_blockers)
        )

    match Transition.select(bead.status):
        case Transition.START:  # T-START-01
            patch = BeadPatch.start(bead)
        case Transition.START_AGAIN:  # T-START-02
            return HookReply.pass_through()
        case Transition.START_CLOSED:  # T-START-03
            return HookReply.refused(Refusal(ErrorId.BEAD_CLOSED, bead=bead.id))
        case Transition.START_NOT_READY:  # T-START-04
            return HookReply.refused(
                Refusal(ErrorId.BEAD_NOT_READY, bead=bead.id, status=bead.status.name)
            )

    if (failed := beads.update(patch, actor=req.caller)) is not None:
        return HookReply.refused(failed)
    return HookReply.pass_through()


if __name__ == "__main__":
    print(run_hook(sys.stdin.read(), Hook.TASK_START, hook))
