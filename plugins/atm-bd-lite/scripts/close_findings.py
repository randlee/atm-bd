"""Check poured findings and the sprint's blockers using the supplied beads."""

from pathlib import Path

from atm_bd.models.route_contract import load_script
from atm_bd_types import ErrorId, HookReply, Refusal

close = load_script(Path(__file__).with_name("close_common.py"))


def metadata(bead):
    value = getattr(bead, "metadata", None)
    return value.model_dump() if hasattr(value, "model_dump") else value or {}


def run(req, variables, beads):
    if variables.self_certify:
        return close(req, variables, beads)
    task, sprint = beads[req.task_id], beads.get(variables.sprint)
    if metadata(task).get("sprint_bead") != variables.sprint or sprint is None:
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
        return HookReply.refused(
            Refusal(ErrorId.FINDINGS_NOT_POURED, ids=missing, sprint=variables.sprint)
        )
    return close(req, variables, beads)
