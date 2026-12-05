"""Local-only dispatch-gate checks for task hooks."""

from __future__ import annotations

import re
import subprocess
from collections.abc import Callable, Collection
from dataclasses import dataclass
from pathlib import Path

from atm_bd_types import ErrorId, Refusal, Report

from . import COMMAND_TIMEOUT_SECONDS

FETCH_TIMEOUT_SECONDS = 10
GitRunner = Callable[..., subprocess.CompletedProcess[str]]


@dataclass(frozen=True)
class DispatchGateWorktree:
    path: str
    branch: str | None
    head: str


@dataclass(frozen=True)
class DispatchGateMerge:
    branch_on_origin: bool
    base_branch_exists: bool
    conflicting_files: tuple[str, ...]


def _run_dispatch_gate_git(
    repo: Path,
    *args: str,
    phase: str,
    run: GitRunner,
    timeout: float = COMMAND_TIMEOUT_SECONDS,
    ok_codes: tuple[int, ...] = (0,),
) -> subprocess.CompletedProcess[str] | Refusal:
    try:
        result = run(
            ["git", *args],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return Refusal(ErrorId.GIT_UNAVAILABLE, phase=phase, reason=str(error))
    if result.returncode in ok_codes:
        return result
    return Refusal(
        ErrorId.GIT_UNAVAILABLE,
        phase=phase,
        reason=result.stderr.strip() or f"git {' '.join(args)} exited {result.returncode}",
    )


def dispatch_gate_fetch(repo: Path, *, phase: str, run: GitRunner = subprocess.run) -> Refusal | None:
    """Copy of the orchestration source fetch check, adapted to Refusal."""
    result = _run_dispatch_gate_git(
        repo,
        "fetch",
        "origin",
        "--prune",
        phase=phase,
        run=run,
        timeout=FETCH_TIMEOUT_SECONDS,
    )
    return result if isinstance(result, Refusal) else None


def dispatch_gate_worktrees(
    repo: Path, *, phase: str, run: GitRunner = subprocess.run
) -> tuple[DispatchGateWorktree, ...] | Refusal:
    """Copy of the orchestration worktree list and porcelain parser."""
    result = _run_dispatch_gate_git(repo, "worktree", "list", "--porcelain", phase=phase, run=run)
    if isinstance(result, Refusal):
        return result
    rows: list[DispatchGateWorktree] = []
    current: dict[str, str] = {}
    for line in [*result.stdout.splitlines(), ""]:
        if not line:
            if "head" in current:
                rows.append(DispatchGateWorktree(current["path"], current.get("branch"), current["head"]))
                current = {}
        elif line.startswith("worktree "):
            current["path"] = line.removeprefix("worktree ")
        elif line.startswith("HEAD "):
            current["head"] = line.removeprefix("HEAD ")
        elif line.startswith("branch refs/heads/"):
            current["branch"] = line.removeprefix("branch refs/heads/")
    return tuple(rows)


def _conflict_output(stdout: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Copy of orchestration's merge-tree -z --name-only output parser."""
    head, _, informational = stdout.partition("\0\0")
    files = tuple(head.split("\0")[1:])
    tokens = informational.split("\0")
    messages: list[str] = []
    index = 0
    while index < len(tokens) and tokens[index]:
        index += 1 + int(tokens[index]) + 1
        messages.append(tokens[index].rstrip("\n"))
        index += 1
    return files, tuple(messages)


def dispatch_gate_merge_tree(
    repo: Path, branch: str, target: str, base: str, *, phase: str, run: GitRunner = subprocess.run
) -> DispatchGateMerge | Refusal:
    """Check the bead base after origin/worktree checks, then run merge-tree."""
    if not target or not target.strip():
        return Refusal(
            ErrorId.PHASE_CONFIG_INVALID,
            phase=phase,
            cause="integration_branch target is missing",
            remedy="Set the top-level integration_branch in the phase file, then retry.",
        )
    if not base:
        return DispatchGateMerge(True, False, ())
    found = _run_dispatch_gate_git(
        repo,
        "rev-parse",
        "--verify",
        "--quiet",
        f"origin/{base}^{{commit}}",
        phase=phase,
        run=run,
        ok_codes=(0, 1),
    )
    if isinstance(found, Refusal):
        return found
    if found.returncode != 0:
        if re.fullmatch(r"[0-9a-fA-F]{40}", base) is None:
            return DispatchGateMerge(True, False, ())
        found = _run_dispatch_gate_git(
            repo,
            "rev-parse",
            "--verify",
            "--quiet",
            f"{base}^{{commit}}",
            phase=phase,
            run=run,
            ok_codes=(0, 1),
        )
        if isinstance(found, Refusal):
            return found
        if found.returncode != 0:
            return DispatchGateMerge(True, False, ())
    result = _run_dispatch_gate_git(
        repo,
        "merge-tree",
        "--write-tree",
        "--name-only",
        "-z",
        f"origin/{target}",
        f"origin/{branch}",
        phase=phase,
        run=run,
        ok_codes=(0, 1),
    )
    if isinstance(result, Refusal):
        return result
    if result.returncode == 0:
        return DispatchGateMerge(True, True, ())
    try:
        files, _messages = _conflict_output(result.stdout)
    except (IndexError, ValueError) as error:
        return Refusal(
            ErrorId.GIT_UNAVAILABLE,
            phase=phase,
            reason=f"git merge-tree returned malformed conflict output: {error}",
        )
    if not files:
        return Refusal(
            ErrorId.GIT_UNAVAILABLE,
            phase=phase,
            reason="git merge-tree reported a conflict without listing files; inspect the repository and retry.",
        )
    return DispatchGateMerge(True, True, tuple(sorted(set(files))))


@dataclass(frozen=True)
class DispatchGateFacts:
    """Facts supplied to a pure profile assignment builder."""

    branch_on_origin: bool
    worktree_exists: bool
    conflicting_files: tuple[str, ...]
    base_branch_exists: bool

    def blocked_reason(self, target: str) -> str | None:
        # Pending record: preserve the dispatch gate failure priority (origin, worktree, base, merge).
        if not self.branch_on_origin:
            return "branch not on origin"
        if not self.worktree_exists:
            return "worktree missing"
        if not self.base_branch_exists:
            return "base branch missing"
        if self.conflicting_files:
            files = ", ".join(self.conflicting_files)
            return f"merge conflict with {target} ({files})"
        return None


def dispatch_gate_facts(
    repo: Path,
    branch: str,
    target: str,
    base: str,
    rows: Collection[DispatchGateWorktree],
    *,
    phase: str,
    run: GitRunner = subprocess.run,
) -> DispatchGateFacts | Refusal:
    """Build one branch's facts from the local refs after the tick's single fetch."""
    if branch:
        branch_ref = _run_dispatch_gate_git(
            repo,
            "rev-parse",
            "--verify",
            "--quiet",
            f"origin/{branch}^{{commit}}",
            phase=phase,
            run=run,
            ok_codes=(0, 1),
        )
        if isinstance(branch_ref, Refusal):
            return branch_ref
        branch_on_origin = branch_ref.returncode == 0
    else:
        branch_on_origin = False
    exists = any(row.branch == branch for row in rows)
    if not branch_on_origin or not exists:
        return DispatchGateFacts(branch_on_origin, exists, (), True)
    merge = dispatch_gate_merge_tree(repo, branch, target, base, phase=phase, run=run)
    if isinstance(merge, Refusal):
        return merge
    return DispatchGateFacts(
        branch_on_origin=True,
        worktree_exists=exists,
        conflicting_files=merge.conflicting_files,
        base_branch_exists=merge.base_branch_exists,
    )


def dispatch_gate_report(
    facts: DispatchGateFacts,
    *,
    bead_kind: str,
    gated_kinds: Collection[str],
    bead_id: str,
    phase: str,
    wave: str,
    target: str,
    phase_lead: str,
    tick: int,
    branch: str,
    base: str,
    assignee: str | None,
    worktree_path: str = "<path>",
) -> Report | None:
    """Report a held gated bead on each tick; profiles supply the gated kinds."""
    if bead_kind not in gated_kinds:
        return None
    reason = facts.blocked_reason(target)
    if reason is None:
        return None
    if reason == "branch not on origin":
        fix = f"Push branch {branch or '<branch>'} to origin."
    elif reason == "worktree missing":
        fix = f"Create the worktree at {worktree_path}."
    elif reason == "base branch missing":
        fix = f"Push or create base {base or '<base>'}."
    else:
        files = reason.partition("(")[2].removesuffix(")")
        fix = f"Rebase {branch or '<branch>'} onto {target} and resolve {files or '<files>'}."
    dispatched = f"Agents and tasks: {assignee or '<unassigned>'} / {bead_id}."
    return Report(
        f"dispatch-gate:{bead_id}:{tick}",
        phase_lead,
        bead_id,
        f"{phase}: Problem: wave-{wave} blocked due to {reason}\nFix: {fix}\n{dispatched}",
    )


def sha_exists(repo: Path, sha: str, phase: str) -> bool | Refusal:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}"],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
        if result.returncode == 0:
            return True
        if result.returncode == 1:
            return False
        return Refusal(
            ErrorId.CACHE_UNAVAILABLE,
            phase=phase,
            reason=result.stderr.strip() or f"git rev-parse exited {result.returncode}",
        )
    except (OSError, subprocess.SubprocessError) as error:
        return Refusal(ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=str(error))
