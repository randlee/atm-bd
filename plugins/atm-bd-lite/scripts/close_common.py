"""Close a routed lite task after its findings and ownership checks."""

from atm_bd_types import ErrorId, HookAction, HookReply, Refusal, same_agent
from models.close import Findings, Refused


def metadata(bead):
    value = getattr(bead, "metadata", None)
    return value.model_dump() if hasattr(value, "model_dump") else value or {}


def run(req, variables, beads):
    bead = beads.get(req.task_id)
    if isinstance(variables, Findings) and not variables.self_certify:
        sprint = beads.get(variables.sprint)
        if metadata(bead).get("sprint_bead") != variables.sprint or sprint is None:
            return HookReply.refused(
                Refusal(
                    ErrorId.REQUEST_INVALID,
                    field="sprint",
                    fix="use the task's sprint bead",
                )
            )
        missing = [
            ident
            for ident in variables.finding_ids
            if ident not in beads
            or metadata(beads[ident]).get("severity") == "blocking"
            and ident not in sprint.blocks()
        ]
        if missing:
            return HookReply.refused(Refusal(ErrorId.FINDINGS_NOT_POURED, ids=missing, sprint=variables.sprint))
    refused = isinstance(variables, Refused)
    status = getattr(bead, "status", None)
    blocked = status in ("in_progress", "hooked") if refused else status != "closed"
    if (
        not variables.self_certify
        and bead
        and blocked
        and same_agent(getattr(bead, "assignee", None), req.caller, req.caller_team, req.team)
    ):
        code = ErrorId.BEAD_STILL_CLAIMED if refused else ErrorId.BEAD_NOT_CLOSED
        return HookReply.refused(Refusal(code, bead=req.task_id))
    return HookReply.handled([HookAction.close_original(req), HookAction.cron_trigger(variables.phase)])
