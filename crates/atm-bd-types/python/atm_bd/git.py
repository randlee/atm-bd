"""Local-only git checks for task hooks."""

from __future__ import annotations

import subprocess
from pathlib import Path

from atm_bd_types import ErrorId, Refusal


def _run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, timeout=2.5, check=False)


def sha_exists(repo: Path, sha: str, phase: str) -> bool | Refusal:
    try:
        result = _run(repo, "cat-file", "-e", f"{sha}^{{commit}}")
        if result.returncode == 0:
            return True
        if result.returncode == 1:
            return False
        return Refusal(
            ErrorId.CACHE_UNAVAILABLE,
            phase=phase,
            reason=result.stderr.strip() or f"git exited {result.returncode}",
        )
    except (OSError, subprocess.SubprocessError) as error:
        return Refusal(ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=str(error))


def merge_base(repo: Path, branch: str, base: str, phase: str) -> bool | Refusal:
    try:
        result = _run(repo, "merge-base", "--is-ancestor", base, branch)
        if result.returncode == 0:
            return True
        if result.returncode == 1:
            return False
        return Refusal(
            ErrorId.CACHE_UNAVAILABLE,
            phase=phase,
            reason=result.stderr.strip() or f"git merge-base exited {result.returncode}",
        )
    except (OSError, subprocess.SubprocessError) as error:
        return Refusal(ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=str(error))
