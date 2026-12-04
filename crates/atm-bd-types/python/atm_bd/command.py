"""Shared bounded subprocess runner for bd and ATM CLI calls."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path

from atm_bd_types import ErrorId, Refusal

CommandRunner = Callable[..., subprocess.CompletedProcess[str]]


def run(
    args: list[str],
    *,
    cwd: Path,
    phase: str,
    error_id: ErrorId,
    timeout: float,
    runner: CommandRunner | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str] | Refusal:
    """Run one CLI command with the framework's common timeout."""
    try:
        return (runner or subprocess.run)(
            args,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return Refusal(error_id, phase=phase, reason=str(error) or "command failed")
