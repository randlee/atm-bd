"""Guard refused or cancelled closes while the caller still owns the claim."""

from atm_bd_types import ErrorId, HookAction, HookReply, Refusal, same_agent


def run(req, variables, beads):
    bead = beads.get(req.task_id)
    if (
        not variables.self_certify
        and bead
        and getattr(bead, "status", None) in ("in_progress", "hooked")
        and same_agent(
            getattr(bead, "assignee", None), req.caller, req.caller_team, req.team
        )
    ):
        return HookReply.refused(Refusal(ErrorId.BEAD_STILL_CLAIMED, bead=req.task_id))
    return HookReply.handled(
        [HookAction.close_original(req), HookAction.cron_trigger(variables.phase)]
    )
