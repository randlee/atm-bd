"""Registry of locally installed plugin asset directories."""

from __future__ import annotations

import shutil
from importlib.metadata import entry_points
from pathlib import Path


def registry() -> dict[str, Path]:
    """Resolve plugin names to asset roots; extensions register an entry point.

    An ``atm_bd.plugins`` entry point names a module attribute containing the
    local directory with optional ``skills``, ``agents`` and ``references`` subdirectories.
    """
    plugins = {"atm-bd-lite": Path(__file__).parent / "assets"}
    for entry in entry_points(group="atm_bd.plugins"):
        if entry.name in plugins:
            raise ValueError(f"duplicate plugin: {entry.name}")
        plugins[entry.name] = Path(entry.load())
    return plugins


def install(name: str, repo: Path) -> None:
    plugins = registry()
    if name not in plugins:
        raise ValueError(f"unknown plugin {name!r}; available: {', '.join(sorted(plugins))}")
    if not repo.is_dir():
        raise ValueError(f"target repository does not exist: {repo}")
    root = plugins[name]
    sources = [(root / kind, repo / ".claude" / kind) for kind in ("skills", "agents", "references")]
    if not any(source.is_dir() for source, _ in sources):
        raise ValueError(f"plugin {name!r} has no skills or agents: {root}")
    for source, destination in sources:
        if source.is_dir():
            shutil.copytree(source, destination, dirs_exist_ok=True)
