"""Helpers for lite close evidence checks."""

import subprocess
from pathlib import Path

import atm_bd_types as types

TIMEOUT_MS = 2500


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


def check_ancestry(req, bead, owner, git_ancestor):
    base = owner.bead_base
    if not base:
        return None
    result = git_ancestor(owner.repo_root, bead.branch, base)
    if isinstance(result, types.Refusal):
        return result
    if result == 1:
        return types.Refusal(
            types.ErrorId.BRANCH_MISSING_BASE, branch=bead.branch, base=base
        )
    if result != 0:
        return types.Refusal(
            types.ErrorId.CACHE_UNAVAILABLE,
            phase=req.phase,
            reason=f"git merge-base exited {result}",
        )
    return None


def git_ancestor(root: Path, branch: str, base: str, phase: str):
    base_ref = f"origin/{base.removeprefix('origin/')}"
    branch_ref = f"origin/{branch.removeprefix('origin/')}"
    try:
        fetch = subprocess.run(
            [
                "git",
                "fetch",
                "origin",
                base_ref.removeprefix("origin/"),
                branch_ref.removeprefix("origin/"),
            ],
            check=False,
            capture_output=True,
            text=True,
            cwd=root,
            timeout=TIMEOUT_MS / 1000,
        )
        if fetch.returncode:
            return types.Refusal(
                types.ErrorId.CACHE_UNAVAILABLE,
                phase=phase,
                reason=fetch.stderr.strip() or f"git fetch exited {fetch.returncode}",
            )
        return subprocess.run(
            ["git", "merge-base", "--is-ancestor", base_ref, branch_ref],
            check=False,
            capture_output=True,
            text=True,
            cwd=root,
            timeout=TIMEOUT_MS / 1000,
        ).returncode
    except (OSError, subprocess.SubprocessError) as error:
        return types.Refusal(
            types.ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=str(error)
        )
