"""Close a routed lite task after its findings and ownership checks."""

import re
import time

from atm_bd_types import ErrorId, HookAction, HookReply, Outcome, Refusal, same_agent
from route_owner import read


def run(req, variables):
    values = req.template_vars() or {}
    actions = [HookAction.close_original(req), HookAction.cron_trigger(variables.phase)]
    certify = variables.certify
    expected = f"I certify bead {req.task_id} is closed"
    if certify and certify != expected:
        return Refusal(ErrorId.REQUEST_INVALID, field="certify", fix=f"use {expected}")
    refused = req.outcome in (Outcome.REFUSED, Outcome.CANCELLED)
    kind = req.template_type()
    if not refused and (
        kind in ("dev-close", "land-close")
        or certify
        and kind in ("qa-pass", "qa-findings")
    ):
        evidence = (
            values.get("sha")
            if kind in ("qa-pass", "qa-findings")
            else values.get("head") or values.get("sha")
        )
        if not re.fullmatch(r"[0-9a-f]{40}", str(evidence or "")):
            return Refusal(
                ErrorId.FIX_EVIDENCE, cause="head or sha must be a 40-hex commit"
            )
    if certify:
        return HookReply.handled(actions)
    deadline = time.monotonic() + 1.5
    beads = read(req, [req.task_id], deadline)
    if isinstance(beads, (Refusal, HookReply)):
        return beads
    bead = beads.get(req.task_id)
    stage = (
        next((label for label in bead.labels or [] if label.startswith("stage:")), None)
        if bead
        else None
    )
    if not stage:
        return HookReply.not_applicable()
    if not refused and stage == "stage:qa":
        ids = values.get("ids", [])
        if not isinstance(ids, list) or any(
            not isinstance(ident, str) or not ident for ident in ids
        ):
            return Refusal(ErrorId.FINDINGS_IDS_INVALID)
        sprint = dict(bead.metadata or {}).get("sprint_bead")
        found = read(req, [sprint, *ids], deadline) if sprint else {}
        if isinstance(found, Refusal):
            return found
        found = {} if isinstance(found, HookReply) else found
        blockers = found[sprint].blocks() if sprint in found else []
        missing = [
            ident
            for ident in ids
            if ident not in found
            or dict(found[ident].metadata or {}).get("severity") == "blocking"
            and ident not in blockers
        ]
        if missing:
            return Refusal(
                ErrorId.FINDINGS_NOT_POURED, ids=missing, sprint=sprint or ""
            )
    blocked = (
        bead.status in ("in_progress", "hooked") if refused else bead.status != "closed"
    )
    if blocked and same_agent(bead.assignee, req.caller, req.caller_team, req.team):
        return Refusal(
            ErrorId.BEAD_STILL_CLAIMED if refused else ErrorId.BEAD_NOT_CLOSED,
            bead=req.task_id,
        )
    return HookReply.handled(actions)
