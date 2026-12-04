"""Local-only Git checks for task hooks."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from atm_bd_types import ErrorId, Refusal

from . import COMMAND_TIMEOUT_SECONDS

FETCH_TIMEOUT_SECONDS = 60
GitRunner = Callable[..., subprocess.CompletedProcess[str]]


@dataclass(frozen=True)
class GateWorktree:
    path: str
    branch: str | None
    head: str


@dataclass(frozen=True)
class GateMerge:
    branch: str
    target: str
    clean: bool
    files: tuple[str, ...]
    messages: tuple[str, ...]


def _run_gate_git(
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
        return Refusal(ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=str(error))
    if result.returncode in ok_codes:
        return result
    return Refusal(
        ErrorId.CACHE_UNAVAILABLE,
        phase=phase,
        reason=result.stderr.strip() or f"git {' '.join(args)} exited {result.returncode}",
    )


def fetch(repo: Path, *, phase: str, run: GitRunner = subprocess.run) -> Refusal | None:
    """Copy of the orchestration Git source fetch gate, adapted to Refusal."""
    result = _run_gate_git(
        repo,
        "fetch",
        "origin",
        "--prune",
        phase=phase,
        run=run,
        timeout=FETCH_TIMEOUT_SECONDS,
    )
    return result if isinstance(result, Refusal) else None


def worktrees(repo: Path, *, phase: str, run: GitRunner = subprocess.run) -> tuple[GateWorktree, ...] | Refusal:
    """Copy of the orchestration worktree-list gate and porcelain parser."""
    result = _run_gate_git(repo, "worktree", "list", "--porcelain", phase=phase, run=run)
    if isinstance(result, Refusal):
        return result
    rows: list[GateWorktree] = []
    current: dict[str, str] = {}
    for line in [*result.stdout.splitlines(), ""]:
        if not line:
            if "head" in current:
                rows.append(GateWorktree(current["path"], current.get("branch"), current["head"]))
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


def merge_tree(
    repo: Path, branch: str, target: str, *, phase: str, run: GitRunner = subprocess.run
) -> GateMerge | Refusal:
    """Copy of orchestration's origin-ref and merge-tree gate."""
    for ref in (f"origin/{target}", f"origin/{branch}"):
        found = _run_gate_git(
            repo,
            "rev-parse",
            "--verify",
            "--quiet",
            f"{ref}^{{commit}}",
            phase=phase,
            run=run,
            ok_codes=(0, 1),
        )
        if isinstance(found, Refusal):
            return found
        if found.returncode == 1:
            return Refusal(
                ErrorId.CACHE_UNAVAILABLE,
                phase=phase,
                reason=f"origin ref {ref} is missing",
            )
    result = _run_gate_git(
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
        return GateMerge(branch, target, True, (), ())
    files, messages = _conflict_output(result.stdout)
    return GateMerge(branch, target, False, files, messages)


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
