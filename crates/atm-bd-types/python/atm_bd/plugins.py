"""Registry of locally installed plugin asset directories."""

from __future__ import annotations

import shutil
import sys
from importlib.metadata import entry_points
from pathlib import Path

import tomlkit

from . import __version__
from .cache_preflight import require_cache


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


def record_python(repo: Path) -> None:
    """Record the interpreter containing atm-bd for installed hook bootstraps."""
    record = repo / ".atm-bd" / "installed.toml"
    try:
        document = tomlkit.parse(record.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ValueError(f"{record} is missing") from error
    except tomlkit.exceptions.ParseError as error:
        raise ValueError(f"{record} is invalid") from error
    section = document.get("atm-bd")
    if not isinstance(section, dict):
        raise TypeError(f"{record} must contain [atm-bd]")
    section["python"] = str(Path(sys.executable).absolute())
    record.write_text(tomlkit.dumps(document), encoding="utf-8")
    (record.parent / "python").write_text(f"{Path(sys.executable).absolute()}\n", encoding="utf-8")


def install(name: str, repo: Path) -> None:
    plugins = registry()
    if name not in plugins:
        raise ValueError(f"unknown plugin {name!r}; available: {', '.join(sorted(plugins))}")
    if not repo.is_dir():
        raise ValueError(f"target repository does not exist: {repo}")
    require_cache()
    root = plugins[name]
    sources = [(root / kind, repo / ".claude" / kind) for kind in ("skills", "agents", "references")]
    if not any(source.is_dir() for source, _ in sources):
        raise ValueError(f"plugin {name!r} has no skills or agents: {root}")
    if __version__ is None:
        raise ValueError("cannot record installation: atm-bd version is unknown")
    record = repo / ".atm-bd" / "installed.toml"
    document = tomlkit.parse(record.read_text(encoding="utf-8")) if record.exists() else tomlkit.document()
    if "atm-bd" not in document:
        document["atm-bd"] = tomlkit.table()
    document["atm-bd"]["version"] = __version__
    document["atm-bd"]["python"] = str(Path(sys.executable).absolute())
    for source, destination in sources:
        if source.is_dir():
            shutil.copytree(source, destination, dirs_exist_ok=True)
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(tomlkit.dumps(document), encoding="utf-8")
    (record.parent / "python").write_text(f"{Path(sys.executable).absolute()}\n", encoding="utf-8")
