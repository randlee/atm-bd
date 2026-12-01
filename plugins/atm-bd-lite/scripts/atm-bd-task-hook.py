#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["atm-bd-types==0.4.0"]
# ///
"""task.close: hooks/task-close.md. One write, to the caller's own bead."""
import json
import subprocess
import sys
import tomllib
from pathlib import Path

import atm_bd_types as types
from atm_bd_types._stores import CacheStore, PhaseFilesCli

TIMEOUT_MS = 2500


def hook(req: types.HookRequest, beads: types.BeadStore, phases: types.PhaseFiles) -> types.HookReply:
    if not req.is_phase_task():
        return types.HookReply.not_applicable()

    phase = phases.load(req.phase_config_path, "lite")
    if isinstance(phase, types.Refusal):
        if phase.id == types.ErrorId.PROFILE_MISMATCH:
            try:
                config = tomllib.loads(Path(req.phase_config_path).read_text(encoding="utf-8"))
            except (OSError, tomllib.TOMLDecodeError):
                return types.HookReply.refused(phase)
            if config.get("profile") != "lite":
                return types.HookReply.not_applicable()
        return types.HookReply.refused(phase)
    if phase.profile != "lite":
        return types.HookReply.not_applicable()

    cwd = Path.cwd()
    repo_root = next((path for path in (cwd, *cwd.parents) if (path / ".beads").is_dir()), None)
    if repo_root is None:
        return types.HookReply.refused(types.Refusal(
            types.ErrorId.CACHE_UNAVAILABLE, phase=req.phase, reason=f"no .beads directory at or above {cwd}"
        ))
    try:
        result = subprocess.run(
            # Bound traversal explicitly while covering long ancestry chains.
            ["bd", "dep", "tree", req.task_id, "--max-depth", "50", "--json"],
            check=True,
            capture_output=True,
            text=True,
            cwd=repo_root,
            timeout=TIMEOUT_MS / 1000,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        return types.HookReply.refused(types.Refusal(
            types.ErrorId.CACHE_UNAVAILABLE, phase=req.phase, reason=str(error)
        ))

    try:
        rows = json.loads(result.stdout)
        if not rows:
            raise ValueError("bd dep tree returned no rows")
    except (json.JSONDecodeError, ValueError) as error:
        return types.HookReply.refused(types.Refusal(
            types.ErrorId.CACHE_UNAVAILABLE, phase=req.phase, reason=str(error)
        ))

    try:
        task = rows[0]
        if task["issue_type"] != "task":
            return types.HookReply.not_applicable()
        rows_by_id = {row["id"]: row for row in rows}
        root = phase.key("root")
        if root is None:
            return types.HookReply.refused(types.Refusal(
                types.ErrorId.PHASE_UNREADABLE,
                path=req.phase_config_path,
                profile="lite",
                reason="missing key root",
            ))
        owned = root == task["id"]
        current = rows_by_id.get(root)
        for _ in range(len(rows)):
            if owned or current is None:
                break
            if current["edge_from_parent"] != "parent-child":
                break
            parent_id = current["parent_id"]
            owned = parent_id == task["id"]
            current = rows_by_id.get(parent_id)
        if not owned:
            return types.HookReply.not_applicable()
    except (KeyError, IndexError, TypeError) as error:
        return types.HookReply.refused(types.Refusal(
            types.ErrorId.CACHE_UNAVAILABLE, phase=req.phase, reason=str(error)
        ))

    bead = beads.show(req.task_id)
    if isinstance(bead, types.Refusal):
        return types.HookReply.refused(bead)
    if bead.assignee != req.caller:
        return types.HookReply.refused(types.Refusal(
            types.ErrorId.TASK_NOT_ASSIGNEE, bead=bead.id, agent=bead.assignee or ""
        ))
    if bead.status not in (types.Status.IN_PROGRESS, types.Status.CLOSED):
        return types.HookReply.refused(types.Refusal(types.ErrorId.BEAD_NOT_READY, bead=bead.id))
    transition = types.CloseTransition.select(req, bead)
    if isinstance(transition, types.Refusal):
        return types.HookReply.refused(transition)
    if bead.status == types.Status.CLOSED and transition == types.CloseTransition.GIVE_BACK:
        return types.HookReply.refused(types.Refusal(types.ErrorId.BEAD_CLOSED, bead=bead.id))

    match transition:
        case types.CloseTransition.GIVE_BACK:  # T-CLOSE-01
            if not (reason := req.close_reason):
                return types.HookReply.refused(types.Refusal(types.ErrorId.CLOSE_REASON_EMPTY, bead=bead.id))
            patch, action = types.BeadPatch.reopen(bead), types.HookAction.close(
                req, phase, phase.template(types.Template.REFUSE), reason
            )
        case types.CloseTransition.WORK_CLOSE:  # T-CLOSE-02
            if not req.close_report:
                return types.HookReply.refused(types.Refusal(types.ErrorId.CLOSE_REPORT_NOT_INLINE, bead=bead.id))
            stack = beads.show(bead.stack_bead)
            if isinstance(stack, types.Refusal):
                return types.HookReply.refused(stack)
            layer = stack.layer_for(bead.branch)
            if layer is None:
                return types.HookReply.refused(types.Refusal(
                    types.ErrorId.STACK_NOT_RECORDED, branch=bead.branch or ""
                ))
            patch, action = types.BeadPatch.close(bead, layer), types.HookAction.close(
                req, phase, phase.template(types.Template.DEV_CLOSE), layer
            )
        case types.CloseTransition.QA_PASS:
            verdict = req.qa_pass()
            if isinstance(verdict, types.Refusal):
                return types.HookReply.refused(verdict)
            if bead.checked_bead is None:
                return types.HookReply.refused(types.Refusal(
                    types.ErrorId.QA_NOTHING_TO_REVIEW, bead=bead.id, reason="checked_bead missing"
                ))
            checked = beads.show(bead.checked_bead)
            if isinstance(checked, types.Refusal):
                return types.HookReply.refused(checked)
            target = beads.target_layer(checked)
            if isinstance(target, types.Refusal):
                return types.HookReply.refused(target)
            if target.branch is None:
                return types.HookReply.refused(types.Refusal(types.ErrorId.STACK_NOT_RECORDED, branch=""))
            if verdict.sha != target.head:
                return types.HookReply.refused(types.Refusal(
                    types.ErrorId.QA_NOT_ON_STACK, sha=verdict.sha, branch=target.branch, head=target.head
                ))
            patch, action = types.BeadPatch.close(bead, verdict), types.HookAction.close(
                req, phase, phase.template(types.Template.QA_PASS), verdict
            )
        case types.CloseTransition.QA_FINDINGS:
            verdict = req.qa_findings()
            if isinstance(verdict, types.Refusal):
                return types.HookReply.refused(verdict)
            if bead.checked_bead is None:
                return types.HookReply.refused(types.Refusal(
                    types.ErrorId.QA_NOTHING_TO_REVIEW, bead=bead.id, reason="checked_bead missing"
                ))
            checked = beads.show(bead.checked_bead)
            if isinstance(checked, types.Refusal):
                return types.HookReply.refused(checked)
            target = beads.target_layer(checked)
            if isinstance(target, types.Refusal):
                return types.HookReply.refused(target)
            if target.branch is None:
                return types.HookReply.refused(types.Refusal(types.ErrorId.STACK_NOT_RECORDED, branch=""))
            if verdict.sha != target.head:
                return types.HookReply.refused(types.Refusal(
                    types.ErrorId.QA_NOT_ON_STACK, sha=verdict.sha, branch=target.branch, head=target.head
                ))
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
                if not poured.blocks(bead.sprint if finding.blocking else bead.phase):
                    return types.HookReply.refused(types.Refusal(
                        types.ErrorId.FINDINGS_NOT_POURED, ids=[finding.id], sprint=bead.sprint or ""
                    ))
            patch, action = types.BeadPatch.close(bead, verdict), types.HookAction.close(
                req, phase, phase.template(types.Template.QA_FINDINGS), verdict
            )
        case types.CloseTransition.LAND:
            merged = req.merged()
            if isinstance(merged, types.Refusal):
                return types.HookReply.refused(merged)
            patch, action = types.BeadPatch.close(bead, merged), types.HookAction.close(
                req, phase, phase.template(types.Template.LAND_CLOSE), merged
            )

    if bead.status == types.Status.CLOSED:
        return types.HookReply.handled([action])
    failed = beads.update(patch, actor=req.caller)
    if failed is not None:
        return types.HookReply.refused(failed)
    return types.HookReply.handled([action])


if __name__ == "__main__":
    request = types.HookRequest.parse(sys.stdin.read())
    beads = CacheStore.for_phase(request.phase) if not isinstance(request, types.Refusal) else request
    reply = types.HookReply.refused(beads) if isinstance(beads, types.Refusal) else hook(
        request, beads, PhaseFilesCli()
    )
    print(reply.to_json(types.Hook.TASK_CLOSE))
