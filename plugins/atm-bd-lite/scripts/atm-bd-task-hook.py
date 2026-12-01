#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["atm-bd-types==0.4.0"]
# ///
"""task.close: hooks/task-close.md. One write, to the caller's own bead."""
import json
import subprocess
import sys

import atm_bd_types as types
from atm_bd_types._stores import CacheStore, PhaseFilesCli


def hook(req: types.HookRequest, beads: types.BeadStore, phases: types.PhaseFiles) -> types.HookReply:
    if not req.is_phase_task(): return types.HookReply.not_applicable()
    if isinstance(phase := phases.load(req.phase_config_path, "lite"), types.Refusal): return types.HookReply.refused(phase)
    try:
        rows = json.loads(subprocess.run(["bd", "dep", "tree", req.task_id, "--json"], check=True, capture_output=True, text=True).stdout)
    except subprocess.CalledProcessError as error: return types.HookReply.refused(types.Refusal(types.ErrorId.CACHE_UNAVAILABLE, phase=req.phase, reason=str(error)))
    if not rows or rows[0].get("issue_type") != "task": return types.HookReply.not_applicable()
    bead = beads.show(req.task_id)
    if isinstance(bead, types.Refusal): return types.HookReply.refused(bead)
    root = phase.key("root")
    path = {rows[0]["id"]}
    path.update(row["id"] for row in rows[1:] if row.get("parent_id") in path and row.get("edge_from_parent") == "parent-child")
    if root not in path: return types.HookReply.not_applicable()
    if bead.assignee != req.caller: return types.HookReply.refused(types.Refusal(types.ErrorId.TASK_NOT_ASSIGNEE, bead=bead.id, agent=bead.assignee or ""))
    if bead.status not in (types.Status.IN_PROGRESS, types.Status.CLOSED): return types.HookReply.refused(types.Refusal(types.ErrorId.BEAD_NOT_READY, bead=bead.id))
    if isinstance(transition := types.CloseTransition.select(req, bead), types.Refusal):
        return types.HookReply.refused(transition)
    if bead.status == types.Status.CLOSED and transition == types.CloseTransition.GIVE_BACK:
        return types.HookReply.refused(types.Refusal(types.ErrorId.BEAD_CLOSED, bead=bead.id))
    match transition:
        case types.CloseTransition.GIVE_BACK:  # T-CLOSE-01
            if not (reason := req.close_reason):
                return types.HookReply.refused(types.Refusal(types.ErrorId.CLOSE_REASON_EMPTY, bead=bead.id))
            patch, action = types.BeadPatch.reopen(bead), types.HookAction.close(req, phase, phase.template(types.Template.REFUSE), reason)
        case types.CloseTransition.WORK_CLOSE:  # T-CLOSE-02
            if not req.close_report:
                return types.HookReply.refused(types.Refusal(types.ErrorId.CLOSE_REPORT_NOT_INLINE, bead=bead.id))
            if isinstance(stack := beads.show(bead.stack_bead), types.Refusal):
                return types.HookReply.refused(stack)
            if (layer := stack.layer_for(bead.branch)) is None:
                return types.HookReply.refused(types.Refusal(types.ErrorId.STACK_NOT_RECORDED, branch=bead.branch or ""))
            patch, action = types.BeadPatch.close(bead, layer), types.HookAction.close(req, phase, phase.template(types.Template.DEV_CLOSE), layer)
        case types.CloseTransition.QA_PASS:  # T-CLOSE-03
            if isinstance(verdict := req.qa_pass(), types.Refusal):
                return types.HookReply.refused(verdict)
            if bead.checked_bead is None:
                return types.HookReply.refused(types.Refusal(types.ErrorId.QA_NOTHING_TO_REVIEW, bead=bead.id, reason="checked_bead missing"))
            if isinstance(checked := beads.show(bead.checked_bead), types.Refusal):
                return types.HookReply.refused(checked)
            if isinstance(target := beads.target_layer(checked), types.Refusal):
                return types.HookReply.refused(target)
            if target.branch is None:
                return types.HookReply.refused(types.Refusal(types.ErrorId.STACK_NOT_RECORDED, branch=""))
            if verdict.sha != target.head:
                return types.HookReply.refused(types.Refusal(types.ErrorId.QA_NOT_ON_STACK, sha=verdict.sha, branch=target.branch, head=target.head))
            patch, action = types.BeadPatch.close(bead, verdict), types.HookAction.close(req, phase, phase.template(types.Template.QA_PASS), verdict)
        case types.CloseTransition.QA_FINDINGS:  # T-CLOSE-04
            if isinstance(verdict := req.qa_findings(), types.Refusal):
                return types.HookReply.refused(verdict)
            if bead.checked_bead is None:
                return types.HookReply.refused(types.Refusal(types.ErrorId.QA_NOTHING_TO_REVIEW, bead=bead.id, reason="checked_bead missing"))
            if isinstance(checked := beads.show(bead.checked_bead), types.Refusal):
                return types.HookReply.refused(checked)
            if isinstance(target := beads.target_layer(checked), types.Refusal):
                return types.HookReply.refused(target)
            if target.branch is None:
                return types.HookReply.refused(types.Refusal(types.ErrorId.STACK_NOT_RECORDED, branch=""))
            if verdict.sha != target.head:
                return types.HookReply.refused(types.Refusal(types.ErrorId.QA_NOT_ON_STACK, sha=verdict.sha, branch=target.branch, head=target.head))
            ids = [finding.id for finding in verdict.findings] + [bead.sprint]
            if any(not finding.blocking for finding in verdict.findings):
                ids.append(bead.phase)
            if (failed := beads.refresh(list(dict.fromkeys(ids)))) is not None:
                return types.HookReply.refused(failed)
            for finding in verdict.findings:  # each poured finding bead exists and blocks the sprint (blocking) or phase bead
                if isinstance(poured := beads.show(finding.id), types.Refusal):
                    return types.HookReply.refused(poured)
                if not poured.blocks(bead.sprint if finding.blocking else bead.phase):
                    return types.HookReply.refused(types.Refusal(types.ErrorId.FINDINGS_NOT_POURED, ids=[finding.id], sprint=bead.sprint or ""))
            patch, action = types.BeadPatch.close(bead, verdict), types.HookAction.close(req, phase, phase.template(types.Template.QA_FINDINGS), verdict)
        case types.CloseTransition.LAND:  # T-CLOSE-05
            if isinstance(merged := req.merged(), types.Refusal):
                return types.HookReply.refused(merged)
            patch, action = types.BeadPatch.close(bead, merged), types.HookAction.close(req, phase, phase.template(types.Template.LAND_CLOSE), merged)

    if bead.status == types.Status.CLOSED:
        return types.HookReply.handled([action])
    if (failed := beads.update(patch, actor=req.caller)) is not None:
        return types.HookReply.refused(failed)
    return types.HookReply.handled([action])

if __name__ == "__main__":
    request = types.HookRequest.parse(sys.stdin.read())
    beads = CacheStore.for_phase(request.phase) if not isinstance(request, types.Refusal) else request
    print((types.HookReply.refused(beads) if isinstance(beads, types.Refusal) else hook(request, beads, PhaseFilesCli())).to_json(types.Hook.TASK_CLOSE))
