"""Phase config and repository selection used by hooks."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from atm_bd_types import Refusal, load_phase_config


def load(path: Path) -> Any | Refusal:
    """Load and validate one phase config through the Rust-backed parser."""
    config = load_phase_config(str(path))
    return config


def task_phase(bead: Any, request: Any, phases: dict[str, Any]) -> str:
    """Use metadata.phase_bead to select a close phase, falling back to request phase."""
    root = bead.phase
    if root is not None:
        return next(
            (name for name, config in phases.items() if config.plugin.settings.get("root") == root),
            "",
        )
    return request.phase


def main_repo(config: Any, cwd: Path) -> Path:
    """Resolve external_repo relative to the hook cwd, or use the local repo."""
    value = config.external_repo
    if value:
        path = Path(value).expanduser()
        return (cwd / path).resolve() if not path.is_absolute() else path.resolve()
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=2.5,
            check=False,
        )
        if result.returncode == 0:
            common = Path(result.stdout.strip())
            if not common.is_absolute():
                common = cwd / common
            return common.resolve().parent
    except (OSError, subprocess.SubprocessError):
        pass
    return cwd
