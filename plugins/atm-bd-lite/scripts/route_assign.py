"""Check the assigned owner of a routed task assignment."""

from atm_bd_types import ErrorId, HookReply, Refusal, same_agent


def run(req, variables, beads):
    bead = beads[req.task_id]
    owner = getattr(bead, "assignee", None)
    if not req.assignee or not same_agent(
        owner, req.assignee, req.assignee_team or req.team, req.team
    ):
        return HookReply.refused(
            Refusal(
                ErrorId.TASK_NOT_ASSIGNEE, bead=req.task_id, agent=owner or "unassigned"
            )
        )
    return HookReply.pass_through()
