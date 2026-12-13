"""The repository configuration shared by profile implementations."""

import subprocess
from pathlib import Path

from atm_bd_types import ErrorId, Refusal

from .bd import issue_prefix
from .cron_errors import CronFailure


class RepoConfigFailure(CronFailure):
    """A typed, actionable repository configuration refusal."""


def _prefix(repo: Path) -> str:
    try:
        result = issue_prefix(
            lambda args: subprocess.run(["bd", *args], cwd=repo, capture_output=True, text=True, check=False, timeout=8)
        )
        if result.returncode or not result.stdout.strip():
            raise ValueError((result.stderr or "issue prefix is missing").strip())
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        raise RepoConfigFailure(
            Refusal(ErrorId.PHASE_BEADS_INVALID),
            formatted=(
                f"PHASE_BEADS_INVALID: bd config get issue_prefix: {error}. "
                "Initialize Beads or set the issue prefix with `bd config set issue_prefix <prefix>`, "
                "then run `bd config get issue_prefix` and retry atm-bd install."
            ),
        ) from error
