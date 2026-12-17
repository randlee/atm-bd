"""Check the owner of an assigned or started task."""

from atm_bd_types import ErrorId, HookReply, Refusal, same_agent


def run(req, _, beads):
    bead = beads[req.task_id]
    assigning = req.hook == "task.assign"
    target = req.assignee if assigning else req.caller
    team = (req.assignee_team or req.team) if assigning else req.caller_team
    if not target or not same_agent(bead.assignee, target, team, req.team):
        context = {"bead": req.task_id, "agent": bead.assignee or "unassigned"}
        return HookReply.refused(Refusal(ErrorId.TASK_NOT_ASSIGNEE, **context))
    return HookReply.pass_through()
