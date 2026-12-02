#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["atm-bd-types==0.4.0"]
# ///
"""task.close: validate lite ownership and close evidence before one guarded bead write."""

import sys

import atm_bd_types as types
from ownership import OwnedPhase, run_hook


def qa_target(beads, bead, verdict):
    if bead.checked_bead is None:
        return types.Refusal(
            types.ErrorId.QA_NOTHING_TO_REVIEW,
            bead=bead.id,
            reason="checked_bead missing",
        )
    checked = beads.show(bead.checked_bead)
    if isinstance(checked, types.Refusal):
        return checked
    target = beads.target_layer(checked)
    if isinstance(target, types.Refusal):
        return target
    if target.branch is None:
        return types.Refusal(types.ErrorId.STACK_NOT_RECORDED, branch="")
    if verdict.sha != target.head:
        return types.Refusal(
            types.ErrorId.QA_NOT_ON_STACK,
            sha=verdict.sha,
            branch=target.branch,
            head=target.head,
        )
    return target


def hook(
    req: types.HookRequest, beads: types.BeadStore, owner: OwnedPhase, git_ancestor
) -> types.HookReply:
    bead = beads.show(req.task_id)
    if isinstance(bead, types.Refusal):
        return (
            types.HookReply.not_applicable()
            if bead.id == types.ErrorId.BEAD_NOT_FOUND
            else types.HookReply.refused(bead)
        )
    if bead.stage not in (
        types.Stage.DEV,
        types.Stage.FIX,
        types.Stage.QA,
        types.Stage.LAND,
    ):
        return types.HookReply.not_applicable()

    phase = owner.phase
    warning = None
    if bead.assignee != req.caller:
        warning = f"closing agent {req.caller} is not the assignee {bead.assignee or 'unassigned'}"

    def close_action(template: str, vars):
        return types.HookAction.close(req, phase, template, vars, warning=warning or "")

    if bead.status not in (types.Status.IN_PROGRESS, types.Status.CLOSED):
        return types.HookReply.refused(
            types.Refusal(types.ErrorId.BEAD_NOT_READY, bead=bead.id)
        )
    transition = types.CloseTransition.select(req, bead)
    if isinstance(transition, types.Refusal):
        return types.HookReply.refused(transition)
    if (
        bead.status == types.Status.CLOSED
        and transition == types.CloseTransition.GIVE_BACK
    ):
        return types.HookReply.refused(
            types.Refusal(types.ErrorId.BEAD_CLOSED, bead=bead.id)
        )

    match transition:
        case types.CloseTransition.GIVE_BACK:  # T-CLOSE-01
            if not (reason := req.close_reason):
                return types.HookReply.refused(
                    types.Refusal(types.ErrorId.CLOSE_REASON_EMPTY, bead=bead.id)
                )
            patch, action = (
                types.BeadPatch.reopen(bead),
                close_action(phase.template(types.Template.REFUSE), reason),
            )
        case types.CloseTransition.WORK_CLOSE:  # T-CLOSE-02
            if not req.close_report:
                return types.HookReply.refused(
                    types.Refusal(types.ErrorId.CLOSE_REPORT_NOT_INLINE, bead=bead.id)
                )
            if bead.branch is None:
                return types.HookReply.refused(
                    types.Refusal(types.ErrorId.STACK_NOT_RECORDED, branch="")
                )
            stack = beads.show(bead.stack_bead)
            if isinstance(stack, types.Refusal):
                return types.HookReply.refused(stack)
            layer = stack.layer_for(bead.branch)
            if layer is None:
                return types.HookReply.refused(
                    types.Refusal(
                        types.ErrorId.STACK_NOT_RECORDED, branch=bead.branch or ""
                    )
                )
            base = owner.bead_base
            if base:
                result = git_ancestor(owner.repo_root, bead.branch, base)
                if isinstance(result, types.Refusal):
                    return types.HookReply.refused(result)
                if result == 1:
                    return types.HookReply.refused(
                        types.Refusal(
                            types.ErrorId.BRANCH_MISSING_BASE,
                            branch=bead.branch,
                            base=base,
                        )
                    )
                if result != 0:
                    return types.HookReply.refused(
                        types.Refusal(
                            types.ErrorId.CACHE_UNAVAILABLE,
                            phase=req.phase,
                            reason=f"git merge-base exited {result}",
                        )
                    )
            patch, action = (
                types.BeadPatch.close(bead, layer),
                close_action(phase.template(types.Template.DEV_CLOSE), layer),
            )
        case types.CloseTransition.QA_PASS | types.CloseTransition.QA_FINDINGS:
            findings = transition == types.CloseTransition.QA_FINDINGS
            verdict = req.qa_findings() if findings else req.qa_pass()
            if isinstance(verdict, types.Refusal):
                return types.HookReply.refused(verdict)
            target = qa_target(beads, bead, verdict)
            if isinstance(target, types.Refusal):
                return types.HookReply.refused(target)
            if findings:
                ids = [finding.id for finding in verdict.findings] + [bead.sprint]
                if any(not finding.blocking for finding in verdict.findings):
                    ids.append(bead.phase)
                failed = beads.refresh(list(dict.fromkeys(ids)))
                if failed is not None:
                    return types.HookReply.refused(failed)
                for finding in verdict.findings:
                    poured = beads.show(finding.id)
                    if isinstance(poured, types.Refusal):
                        return types.HookReply.refused(poured)
                    if not poured.blocks(
                        bead.sprint if finding.blocking else bead.phase
                    ):
                        return types.HookReply.refused(
                            types.Refusal(
                                types.ErrorId.FINDINGS_NOT_POURED,
                                ids=[finding.id],
                                sprint=bead.sprint or "",
                            )
                        )
            template = (
                types.Template.QA_FINDINGS if findings else types.Template.QA_PASS
            )
            patch, action = (
                types.BeadPatch.close(bead, verdict),
                close_action(phase.template(template), verdict),
            )
        case types.CloseTransition.LAND:
            merged = req.merged()
            if isinstance(merged, types.Refusal):
                return types.HookReply.refused(merged)
            patch, action = (
                types.BeadPatch.close(bead, merged),
                close_action(phase.template(types.Template.LAND_CLOSE), merged),
            )

    if bead.status == types.Status.CLOSED:
        return types.HookReply.handled([action])
    failed = beads.update(patch, actor=req.caller)
    if failed is not None:
        return types.HookReply.refused(failed)
    return types.HookReply.handled([action])


if __name__ == "__main__":
    print(run_hook(sys.stdin.read(), types.Hook.TASK_CLOSE, hook))
