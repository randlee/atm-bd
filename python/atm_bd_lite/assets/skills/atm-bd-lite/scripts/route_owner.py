"""Check the owner of an assigned or started task."""

import time
from pathlib import Path

from atm_bd.bd import Bd, BdError
from atm_bd.collectors import bd
from atm_bd.models.beads import Bead
from atm_bd_types import ErrorId, HookReply, Refusal, same_agent


def read(req, ids, deadline):
    if len(ids) > 1:
        result = bd.collect(req.phase, "", Path.cwd(), deadline=deadline, ids=ids)
        if result.failure:
            return Refusal(
                ErrorId.CACHE_UNAVAILABLE,
                phase=req.phase,
                reason=f"{result.failure.error}. {result.failure.fix}",
            )
        try:
            return {row["id"]: Bead.model_validate(row) for row in result.data["rows"]}
        except (ValueError, TypeError) as error:
            return Refusal(
                ErrorId.CACHE_UNAVAILABLE, phase=req.phase, reason=str(error)
            )
    try:
        return {
            row["id"]: Bead.model_validate(row)
            for row in Bd(Path.cwd(), deadline=deadline).show(ids)
        }
    except BdError as error:
        if f"Issue {ids[0]} not found" in str(error):  # bd 1.3.4 stderr
            return HookReply.not_applicable()  # ADR-ABD-0003: not a bead here
        return Refusal(ErrorId.CACHE_UNAVAILABLE, phase=req.phase, reason=str(error))


def run(req, _):
    beads = read(req, [req.task_id], time.monotonic() + 1.5)
    if isinstance(beads, (Refusal, HookReply)):
        return beads
    bead = beads.get(req.task_id)
    if bead is None or not any(
        label.startswith("stage:") for label in bead.labels or []
    ):
        return HookReply.not_applicable()
    assigning = req.hook == "task.assign"
    target = req.assignee if assigning else req.caller
    team = (req.assignee_team or req.team) if assigning else req.caller_team
    if not target or not same_agent(bead.assignee, target, team, req.team):
        return Refusal(
            ErrorId.TASK_NOT_ASSIGNEE,
            bead=req.task_id,
            agent=bead.assignee or "unassigned",
        )
    return HookReply.pass_through()
