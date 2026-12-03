"""REQ-ABL-0020 applicability rule."""

from pathlib import Path
from typing import Any

from atm_bd_types import ErrorId, Refusal


def phase_applies(task_id: str, phase_name: str, repo: Path, beads: Any, bead: Any = None) -> bool | Refusal:
    """A configured phase applies only when the task is a bead in this repo."""
    path = repo / ".atm-bd" / f"phase-{phase_name}.toml"
    if not path.is_file():
        return False
    if bead is None:
        bead = beads.show(task_id)
        if isinstance(bead, Refusal):
            if bead.id == ErrorId.BEAD_NOT_FOUND:
                return False
            return bead
    return True
