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
            f"INFO BEAD_PREFIX_UNAVAILABLE: {error}; install bd and run `bd init` if needed, then re-run `atm-bd install`."
        )
        return None
