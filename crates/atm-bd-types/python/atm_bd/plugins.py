"""Registry of locally installed plugin asset directories."""

from __future__ import annotations

import shutil
import sys
from importlib.metadata import entry_points
from pathlib import Path, PurePosixPath

import tomlkit

from . import __version__
from .cache_preflight import require_cache

HARNESS_DIRS = (".claude", ".codex", ".cursor")
ASSET_KINDS = ("skills", "agents", "references")


def registry() -> dict[str, Path]:
    """Resolve plugin names to asset roots; extensions register an entry point.

    An ``atm_bd.plugins`` entry point names a module attribute containing the
    local directory with optional ``skills``, ``agents``, ``references`` and ``formulas`` subdirectories.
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
    except ValueError as error:
        raise ValueError(f"{record} is invalid") from error
    section = document.get("atm-bd")
    if not isinstance(section, dict):
        raise TypeError(f"{record} must contain [atm-bd]")
    section["python"] = str(Path(sys.executable).absolute())
    record.write_text(tomlkit.dumps(document), encoding="utf-8")
    (record.parent / "python").write_text(f"{Path(sys.executable).absolute()}\n", encoding="utf-8")


def _recorded_paths(value: object) -> set[str]:
    """Accept only relative asset paths; never delete outside a harness."""
    if not isinstance(value, list):
        return set()
    paths = set()
    for item in value:
        if not isinstance(item, str):
            continue
        path = PurePosixPath(item)
        if (
            not path.is_absolute()
            and len(path.parts) > 1
            and path.parts[0] in (*ASSET_KINDS, "formulas")
            and ".." not in path.parts
        ):
            paths.add(path.as_posix())
    return paths


def _prune_empty(directory: Path, boundary: Path) -> None:
    while directory != boundary:
        try:
            directory.rmdir()
        except OSError:
            return
        directory = directory.parent


def _remove_bytecode(source: Path, root: Path, protected: set[str]) -> None:
    if source.suffix != ".py":
        return
    cache = source.parent / "__pycache__"
    if cache.is_symlink() or not cache.is_dir():
        return
    prefix = f"{source.stem}."
    for bytecode in cache.iterdir():
        if (
            bytecode.name.startswith(prefix)
            and bytecode.name.endswith(".pyc")
            and bytecode.relative_to(root).as_posix() not in protected
            and (bytecode.is_file() or bytecode.is_symlink())
        ):
            bytecode.unlink()
    _prune_empty(cache, source.parent)


def _remove_stale(repo: Path, stale: set[str], protected: set[str]) -> None:
    for relative in sorted(stale):
        parts = PurePosixPath(relative).parts
        roots = (repo / ".beads",) if parts[0] == "formulas" else tuple(repo / name for name in HARNESS_DIRS)
        for root in roots:
            path = root.joinpath(*parts)
            if not path.parent.resolve().is_relative_to(root.resolve()):
                continue
            if path.is_dir() and not path.is_symlink():
                continue
            if path.is_file() or path.is_symlink():
                path.unlink()
            _remove_bytecode(path, root, protected)
            _prune_empty(path.parent, root / parts[0])


def _copy_tree(source: Path, target: Path, root: Path, copied: set[str]) -> None:
    if not source.is_dir():
        return

    def copy_file(source_file: str, destination: str) -> str:
        result = shutil.copy2(source_file, destination)
        copied.add(Path(destination).relative_to(root).as_posix())
        return result

    shutil.copytree(source, target, dirs_exist_ok=True, copy_function=copy_file)


def _copy_assets(root: Path, repo: Path) -> set[str]:
    copied: set[str] = set()
    for harness in HARNESS_DIRS:
        target = repo / harness
        for kind in ASSET_KINDS:
            _copy_tree(root / kind, target / kind, target, copied)
    _copy_tree(root / "formulas", repo / ".beads/formulas", repo / ".beads", copied)
    return copied


def install(name: str, repo: Path) -> None:
    plugins = registry()
    if name not in plugins:
        raise ValueError(f"unknown plugin {name!r}; available: {', '.join(sorted(plugins))}")
    if not repo.is_dir():
        raise ValueError(f"target repository does not exist: {repo}")
    require_cache()
    root = plugins[name]
    if not any((root / kind).is_dir() for kind in (*ASSET_KINDS, "formulas")):
        raise ValueError(f"plugin {name!r} has no installable assets: {root}")
    if __version__ is None:
        raise ValueError("cannot record installation: atm-bd version is unknown")
    record = repo / ".atm-bd" / "installed.toml"
    document = tomlkit.parse(record.read_text(encoding="utf-8")) if record.exists() else tomlkit.document()
    if "atm-bd" not in document:
        document["atm-bd"] = tomlkit.table()
    document["atm-bd"]["version"] = __version__
    document["atm-bd"]["python"] = str(Path(sys.executable).absolute())
    section = document["atm-bd"]
    if "plugins" not in section:
        section["plugins"] = tomlkit.table()
    manifests = section["plugins"]
    if not isinstance(manifests, dict):
        raise TypeError(f"{record} must contain a plugin manifest table")
    previous = manifests.get(name, {})
    if not isinstance(previous, dict):
        raise TypeError(f"{record} has an invalid manifest for {name}")
    old_paths = _recorded_paths(previous.get("files"))
    other_paths = set()
    for plugin_name, manifest in manifests.items():
        if plugin_name != name and isinstance(manifest, dict):
            other_paths.update(_recorded_paths(manifest.get("files")))
    current = _copy_assets(root, repo)
    _remove_stale(repo, old_paths - current - other_paths, current | other_paths)
    manifest = tomlkit.table()
    manifest["files"] = sorted(current)
    manifests[name] = manifest
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(tomlkit.dumps(document), encoding="utf-8")
    (record.parent / "python").write_text(f"{Path(sys.executable).absolute()}\n", encoding="utf-8")
