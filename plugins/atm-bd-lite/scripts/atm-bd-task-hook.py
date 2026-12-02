#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["atm-bd-types==0.4.0"]
# ///
"""task.close: validate lite ownership and close evidence before one guarded bead write."""

import sys

import atm_bd_types as types
from atm_bd_types import CloseTransition as Transition
from atm_bd_types import ErrorId as E
from atm_bd_types import HookReply as Reply
from atm_bd_types import Refusal, Stage, Status
from ownership import OwnedPhase, run_hook


def qa_target(beads, bead, verdict):
    if bead.checked_bead is None:
        return Refusal(
            E.QA_NOTHING_TO_REVIEW, bead=bead.id, reason="checked_bead missing"
        )
    checked = beads.show(bead.checked_bead)
    if isinstance(checked, Refusal):
        return checked
    target = beads.target_layer(checked)
    if isinstance(target, Refusal):
        return target
    if target.branch is None:
        return Refusal(E.STACK_NOT_RECORDED, branch="")
    if verdict.sha != target.head:
        return Refusal(
            E.QA_NOT_ON_STACK, sha=verdict.sha, branch=target.branch, head=target.head
        )
    return target


def hook(
    req: types.HookRequest, beads: types.BeadStore, owner: OwnedPhase, git_ancestor
) -> Reply:
    refuse = Reply.refused
    bead = beads.show(req.task_id)
    if isinstance(bead, Refusal):
        return Reply.not_applicable() if bead.id == E.BEAD_NOT_FOUND else refuse(bead)
    if bead.stage not in (Stage.DEV, Stage.FIX, Stage.QA, Stage.LAND):
        return Reply.not_applicable()

    phase = owner.phase

    if bead.status not in (Status.IN_PROGRESS, Status.CLOSED):
        return refuse(Refusal(E.BEAD_NOT_READY, bead=bead.id))
    transition = Transition.select(req, bead)
    if isinstance(transition, Refusal):
        return refuse(transition)
    if bead.status == Status.CLOSED and transition == Transition.GIVE_BACK:
        return refuse(Refusal(E.BEAD_CLOSED, bead=bead.id))

    match transition:
        case Transition.GIVE_BACK:  # T-CLOSE-01
            if not (reason := req.close_reason):
                return refuse(Refusal(E.CLOSE_REASON_EMPTY, bead=bead.id))
            patch = types.BeadPatch.reopen(bead)
            template, evidence = types.Template.REFUSE, reason
        case Transition.WORK_CLOSE:  # T-CLOSE-02
            if not req.close_report:
                return refuse(Refusal(E.CLOSE_REPORT_NOT_INLINE, bead=bead.id))
            if bead.branch is None:
                return refuse(Refusal(E.STACK_NOT_RECORDED, branch=""))
            stack = beads.show(bead.stack_bead)
            if isinstance(stack, Refusal):
                return refuse(stack)
            layer = stack.layer_for(bead.branch)
            if layer is None:
                return refuse(Refusal(E.STACK_NOT_RECORDED, branch=bead.branch or ""))
            base = owner.bead_base
            if base:
                result = git_ancestor(owner.repo_root, bead.branch, base)
                if isinstance(result, Refusal):
                    return refuse(result)
                if result == 1:
                    return refuse(
                        Refusal(E.BRANCH_MISSING_BASE, branch=bead.branch, base=base)
                    )
                if result != 0:
                    return refuse(
                        Refusal(
                            E.CACHE_UNAVAILABLE,
                            phase=req.phase,
                            reason=f"git merge-base exited {result}",
                        )
                    )
            template, evidence = types.Template.DEV_CLOSE, layer
        case Transition.QA_PASS | Transition.QA_FINDINGS:
            findings = transition == Transition.QA_FINDINGS
            verdict = req.qa_findings() if findings else req.qa_pass()
            if isinstance(verdict, Refusal):
                return refuse(verdict)
            target = qa_target(beads, bead, verdict)
            if isinstance(target, Refusal):
                return refuse(target)
            if findings:
                ids = [finding.id for finding in verdict.findings] + [bead.sprint]
                if any(not finding.blocking for finding in verdict.findings):
                    ids.append(bead.phase)
                failed = beads.refresh(list(dict.fromkeys(ids)))
                if failed is not None:
                    return refuse(failed)
                for finding in verdict.findings:
                    poured = beads.show(finding.id)
                    if isinstance(poured, Refusal):
                        return refuse(poured)
                    if not poured.blocks(
                        bead.sprint if finding.blocking else bead.phase
                    ):
                        return refuse(
                            Refusal(
                                E.FINDINGS_NOT_POURED,
                                ids=[finding.id],
                                sprint=bead.sprint or "",
                            )
                        )
            template = (
                types.Template.QA_FINDINGS if findings else types.Template.QA_PASS
            )
            evidence = verdict
        case Transition.LAND:
            merged = req.merged()
            if isinstance(merged, Refusal):
                return refuse(merged)
            template, evidence = types.Template.LAND_CLOSE, merged

    action = types.HookAction.close(req, phase, phase.template(template), evidence)
    if transition != Transition.GIVE_BACK:
        patch = types.BeadPatch.close(bead, evidence)
    if (
        bead.status != Status.CLOSED
        and (failed := beads.update(patch, actor=req.caller)) is not None
    ):
        return refuse(failed)
    return Reply.handled([action])


if __name__ == "__main__":
    print(run_hook(sys.stdin.read(), types.Hook.TASK_CLOSE, hook))
