"""Local-only dispatch-gate checks for task hooks."""

from __future__ import annotations

import subprocess
from pathlib import Path

from atm_bd_types import ErrorId, Refusal

from . import COMMAND_TIMEOUT_SECONDS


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
