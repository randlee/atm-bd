"""Check the caller's ownership of a routed task start."""

from atm_bd_types import ErrorId, HookReply, Refusal, same_agent


def run(req, variables, beads):
    owner = getattr(beads[req.task_id], "assignee", None)
    if not same_agent(owner, req.caller, req.caller_team, req.team):
        return HookReply.refused(
            Refusal(
                ErrorId.TASK_NOT_ASSIGNEE, bead=req.task_id, agent=owner or "unassigned"
            )
        )
    return HookReply.pass_through()
