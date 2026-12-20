"""The repository configuration shared by profile implementations."""

from pathlib import Path

from .bd import Bd, BdError


def _prefix(repo: Path) -> str | None:
    try:
        value = Bd(repo, timeout=8).prefix()
        if not value:
            raise ValueError("issue prefix is missing")
        return value
    except (BdError, ValueError) as error:
        print(
            f"INFO BEAD_PREFIX_UNAVAILABLE: {error}; ask the lead; never run bd init against the shared beads server."
        )
        return None
