# /// script
# requires-python = ">=3.11"
# dependencies = ["atm-bd-types==0.4.0"]
# ///
"""task.assign: diagrams/task-assign.d2."""

TIMEOUT_MS = 2500

import sys

from atm_bd_lite.ownership import OwnedPhase, prepare_assignment, run_hook
from atm_bd_types import BeadStore, Hook, HookReply, HookRequest, Refusal


def hook(req: HookRequest, beads: BeadStore, owner: OwnedPhase) -> HookReply:
    if not req.is_phase_task():
        return HookReply.not_applicable()
    result = prepare_assignment(beads, owner, req.task_id, req.assignee, req.caller)
    if isinstance(result, Refusal):
        return HookReply.refused(result)
    return HookReply.pass_through() if result else HookReply.not_applicable()


if __name__ == "__main__":
    print(run_hook(sys.stdin.read(), Hook.TASK_ASSIGN, hook))
