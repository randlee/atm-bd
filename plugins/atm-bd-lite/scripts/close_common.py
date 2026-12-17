"""Generic close decision for already-routed lite beads."""

from atm_bd_types import ErrorId, HookAction, HookReply, Refusal, same_agent


def run(req, variables, beads):
    bead = beads.get(req.task_id)
    if (
        not variables.self_certify
        and bead
        and getattr(bead, "status", None) != "closed"
        and same_agent(
            getattr(bead, "assignee", None), req.caller, req.caller_team, req.team
        )
    ):
        return HookReply.refused(Refusal(ErrorId.BEAD_NOT_CLOSED, bead=req.task_id))
    return HookReply.handled(
        [HookAction.close_original(req), HookAction.cron_trigger(variables.phase)]
    )
