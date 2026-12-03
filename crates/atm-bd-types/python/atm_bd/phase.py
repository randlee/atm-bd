"""Phase selection and main repository path helpers."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any


def root_hint(path: Path) -> str | None:
    """Read a phase root even when another shared config field is invalid."""
    try:
        with path.open("rb") as stream:
            value = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError):
        return None
    plugin = value.get("plugin")
    root = plugin.get("root") if isinstance(plugin, dict) else None
    return root if isinstance(root, str) else None


def task_phase(bead: Any, request: Any, phases: dict[str, Any]) -> str:
    """Use metadata.phase_bead to select a close phase, falling back to request phase."""
    root = bead.phase
    if root is not None:
        return next(
            (name for name, config in phases.items() if config.plugin.settings.get("root") == root),
            "",
        )
    return request.phase


def main_repo(config: Any, registration_cwd: Path) -> Path:
    """Use external_repo when set; otherwise use ATM's registration cwd."""
    value = config.external_repo
    if not value:
        return registration_cwd
    path = Path(value).expanduser()
    return (registration_cwd / path).resolve() if not path.is_absolute() else path.resolve()
