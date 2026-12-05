"""Registry of locally installed plugin asset directories."""

from __future__ import annotations

import hashlib
import importlib
import re
import shutil
import sys
from importlib.metadata import entry_points
from pathlib import Path, PurePosixPath

import tomlkit
from atm_bd_types import ErrorId, PhaseProfile, Refusal

from . import __version__, marketplace
from .cache_preflight import require_cache

HARNESS_DIRS = (".claude", ".codex", ".cursor")
ASSET_KINDS = ("skills", "agents", "references")
RECORD_KINDS = (*ASSET_KINDS, "assets")
CORE_ROLES_DIR = Path(__file__).with_name("roles")


class RoleManifestError(ValueError):
    """A typed, actionable plugin role manifest refusal."""

    def __init__(self, plugin: str, manifest: Path, reason: str) -> None:
        self.refusal = Refusal(ErrorId.PLUGIN_UNAVAILABLE, plugin=plugin, reason=reason)
        super().__init__(
            f"{self.refusal.message()} Fix roles() or languages() in the {plugin} profile, or restore the declared "
            f"role file under {manifest}, then retry `atm-bd install {plugin}`."
        )


def _role_manifest(profile: PhaseProfile, name: str) -> tuple[Path, dict[str, str]]:
    """Validate the profile's role map; its files are relative to the asset root."""
    base = Path(profile.assets())
    manifest = base
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name) or name in {".", ".."}:
        raise RoleManifestError(name, manifest, "invalid plugin name for role directory")
    roles = profile.roles()
    if not isinstance(roles, dict):
        raise RoleManifestError(name, manifest, "roles() must return a role -> file map")
    parsed = {}
    for role, value in roles.items():
        if not isinstance(role, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", role):
            raise RoleManifestError(name, manifest, "role names must use letters, digits, underscores or hyphens")
        if not isinstance(value, str) or not value:
            raise RoleManifestError(name, manifest, "role paths must be nonempty strings")
        path = PurePosixPath(value)
        if path.is_absolute() or ".." in path.parts or "\\" in value or not path.parts:
            raise RoleManifestError(name, manifest, f"role {role!r} must name a relative file inside the plugin")
        source = base.joinpath(*path.parts)
        try:
            valid = source.resolve().is_relative_to(base.resolve()) and source.is_file()
        except (OSError, RuntimeError):
            valid = False
        if not valid:
            raise RoleManifestError(name, manifest, f"role {role!r} file {value!r} is missing or outside the plugin")
        parsed[role] = value
    return base, parsed


BUILTIN_PROFILES = {"atm-bd-lite": "atm_bd_lite:PhaseProfile"}
PROFILE_METHODS = (
    "name",
    "skill",
    "assets",
    "roles",
    "languages",
    "hooks",
    "crons",
    "validate",
    "start",
    "stop",
    "install",
    "verify_dev_evidence",
    "decide",
    "commands",
    "run_command",
)


class ProfileUnavailable(ValueError):
    """A profile that cannot be imported, constructed or does not implement PhaseProfile."""

    def __init__(self, plugin: str, error: BaseException | str) -> None:
        reason = error if isinstance(error, str) else f"{type(error).__name__}: {error}"
        self.plugin, self.reason = plugin, reason
        self.refusal = Refusal(ErrorId.PLUGIN_UNAVAILABLE, plugin=plugin, reason=reason)
        super().__init__(
            f"{self.refusal.message()} Install the package that provides {plugin} into this interpreter "
            f"({sys.executable}), or fix the error above, then retry."
        )


def load_profile(spec: str) -> PhaseProfile:
    """Import and construct the `package:Class` profile; refuse with the cause when it is unusable."""
    package, _, class_name = spec.partition(":")
    try:
        profile = getattr(importlib.import_module(package), class_name)()
    except Exception as error:
        raise ProfileUnavailable(spec, error) from error
    missing = [method for method in PROFILE_METHODS if not callable(getattr(profile, method, None))]
    if missing:
        raise ProfileUnavailable(spec, f"missing PhaseProfile methods: {', '.join(missing)}")
    return profile


def profiles() -> tuple[dict[str, PhaseProfile], list[ProfileUnavailable]]:
    """Load the built-in profile and every `atm_bd.plugins` entry point, each naming a PhaseProfile class.

    A broken or duplicate entry is skipped and returned as a typed refusal; it never hides the others.
    """
    specs = list(BUILTIN_PROFILES.items())
    specs.extend((entry.name, entry.value) for entry in entry_points(group="atm_bd.plugins"))
    loaded: dict[str, PhaseProfile] = {}
    skipped: list[ProfileUnavailable] = []
    for name, spec in specs:
        if name in loaded:
            skipped.append(ProfileUnavailable(name, f"duplicate plugin name; {spec} is ignored"))
            continue
        try:
            loaded[name] = load_profile(spec)
        except ProfileUnavailable as error:
            skipped.append(ProfileUnavailable(name, f"{spec}: {error.reason}"))
    return loaded, skipped


def registry() -> dict[str, Path]:
    """Resolve plugin names to the asset roots their profiles name, warning about each skipped plugin."""
    loaded, skipped = profiles()
    for error in skipped:
        print(f"warning: {error}", file=sys.stderr)
    return {name: Path(profile.assets()) for name, profile in loaded.items()}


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


def _recorded_paths(value: object, plugin: str) -> set[str]:
    """Accept only relative asset and owned role paths."""
    if not isinstance(value, list):
        return set()
    paths = set()
    for item in value:
        if not isinstance(item, str):
            continue
        path = PurePosixPath(item)
        parts = path.parts
        if path.is_absolute() or ".." in parts or "\\" in item or len(parts) < 2:
            continue
        asset = parts[0] in (*RECORD_KINDS, "formulas")
        base_role = len(parts) == 3 and parts[:2] == (".atm-bd", "base") and parts[2].endswith("-role.md")
        plugin_role = (
            len(parts) == 3
            and parts[0] == f".{plugin}"
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", parts[1]) is not None
            and parts[2] == f"{parts[1]}-role.md"
        )
        if asset or base_role or plugin_role:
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
        if parts[0] == "formulas":
            roots = ((repo / ".beads", repo / ".beads/formulas"),)
        elif parts[0] == ".atm-bd" and parts[1] == "base":
            roots = ((repo, repo / ".atm-bd/base"),)
        elif parts[0].startswith("."):
            roots = ((repo, repo / parts[0]),)
        else:
            roots = tuple((repo / name, repo / name / parts[0]) for name in HARNESS_DIRS)
        for root, boundary in roots:
            path = root.joinpath(*parts)
            if not path.parent.resolve().is_relative_to(root.resolve()):
                continue
            if path.is_dir() and not path.is_symlink():
                continue
            if path.is_file() or path.is_symlink():
                path.unlink()
            _remove_bytecode(path, root, protected)
            _prune_empty(path.parent, boundary)


def _copy_tree(source: Path, target: Path, root: Path, copied: set[str]) -> None:
    if not source.is_dir():
        return

    def copy_file(source_file: str, destination: str) -> str:
        result = shutil.copy2(source_file, destination)
        copied.add(Path(destination).relative_to(root).as_posix())
        return result

    shutil.copytree(source, target, dirs_exist_ok=True, copy_function=copy_file)


def _base_role_files() -> dict[str, Path]:
    if not CORE_ROLES_DIR.is_dir():
        return {}
    result = {}
    for source in sorted(CORE_ROLES_DIR.glob("*.md")):
        role = "qa" if source.name == "quality-mgr.md" else source.stem
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", role) or not source.is_file():
            continue
        if role in result:
            raise RoleManifestError("atm-bd", CORE_ROLES_DIR, f"multiple base files declare role {role!r}")
        result[role] = source
    return result


def _validate_role_destinations(repo: Path, name: str, role_root: Path, roles: dict[str, str]) -> dict[str, Path]:
    base_roles = _base_role_files()
    destinations = [repo / f".{name}" / role / f"{role}-role.md" for role in roles]
    destinations.extend(repo / ".atm-bd" / "base" / f"{role}-role.md" for role in base_roles)
    for destination in destinations:
        try:
            valid = destination.resolve().is_relative_to(repo.resolve())
        except (OSError, RuntimeError):
            valid = False
        if not valid:
            raise RoleManifestError(name, role_root, f"role destination {destination} is outside the repo")
    return base_roles


def _copy_base_roles(repo: Path, copied: set[str], roles: dict[str, Path]) -> None:
    for role, source in roles.items():
        destination = repo / ".atm-bd" / "base" / f"{role}-role.md"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        copied.add(destination.relative_to(repo).as_posix())


def _copy_assets(
    root: Path, repo: Path, name: str, role_root: Path, roles: dict[str, str], base_roles: dict[str, Path]
) -> set[str]:
    copied: set[str] = set()
    for harness in HARNESS_DIRS:
        target = repo / harness
        for kind in ASSET_KINDS:
            _copy_tree(root / kind, target / kind, target, copied)
    _copy_tree(root / "formulas", repo / ".beads/formulas", repo / ".beads", copied)
    _copy_base_roles(repo, copied, base_roles)
    for role, value in roles.items():
        destination = repo / f".{name}" / role / f"{role}-role.md"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(role_root.joinpath(*PurePosixPath(value).parts), destination)
        copied.add(destination.relative_to(repo).as_posix())
    return copied


def _declared_languages(profile: PhaseProfile, name: str) -> set[str]:
    languages = profile.languages()
    if not isinstance(languages, list) or any(not isinstance(item, str) or not item for item in languages):
        raise RoleManifestError(name, Path(profile.assets()), "languages() must return a list of nonempty strings")
    return set(languages)


def _copy_language(package: marketplace.Package, repo: Path) -> set[str]:
    copied = set()
    for harness in HARNESS_DIRS:
        root = repo / harness
        for relative in package.files:
            source = package.root.joinpath(*PurePosixPath(relative).parts)
            destination = root.joinpath(*PurePosixPath(relative).parts)
            if not destination.resolve().is_relative_to(root.resolve()) or not root.resolve().is_relative_to(
                repo.resolve()
            ):
                raise marketplace.MarketplaceError(
                    ErrorId.MARKETPLACE_INVALID,
                    f"Destination {destination} is outside the harness",
                    "Fix the destination and retry.",
                )
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            copied.add(relative)
    return copied


def _language_paths(languages: dict, exclude: str | None = None) -> set[str]:
    paths = set()
    for name, manifest in languages.items():
        if name != exclude and isinstance(manifest, dict):
            paths.update(_recorded_paths(manifest.get("files"), ""))
    return paths


def _destinations(repo: Path, relative: str) -> list[Path]:
    parts = PurePosixPath(relative).parts
    if parts[0] == "formulas":
        return [repo / ".beads" / relative]
    if parts[0].startswith("."):
        return [repo / relative]
    return [repo / harness / relative for harness in HARNESS_DIRS]


def _planned_paths(
    repo: Path,
    root: Path,
    name: str,
    roles: dict[str, str],
    base_roles: dict[str, Path],
    packages: list[marketplace.Package],
) -> set[str]:
    planned = set()
    for kind in (*ASSET_KINDS, "formulas"):
        source = root / kind
        if source.is_dir():
            for item in source.rglob("*"):
                if item.is_file():
                    relative = item.relative_to(root).as_posix()
                    planned.update(path.relative_to(repo).as_posix() for path in _destinations(repo, relative))
    planned.update(f".{name}/{role}/{role}-role.md" for role in roles)
    planned.update(f".atm-bd/base/{role}-role.md" for role in base_roles)
    for package in packages:
        for relative in package.files:
            planned.update(path.relative_to(repo).as_posix() for path in _destinations(repo, relative))
    return planned


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _warn_local_edits(repo: Path, planned: set[str], manifests: list[object]) -> None:
    hashes: dict[str, str] = {}
    for manifest in manifests:
        if isinstance(manifest, dict) and isinstance(manifest.get("sha256"), dict):
            hashes.update(manifest["sha256"])
    for relative in sorted(planned & hashes.keys()):
        path = repo / relative
        if path.is_file() and _sha256(path) != hashes[relative]:
            print(f"{relative} was edited locally; replaced. Put repo-specific rules in quality-policy.md.")


def _record_hashes(repo: Path, manifest, plugin: str) -> None:
    hashes = {}
    for relative in sorted(_recorded_paths(manifest.get("files"), plugin)):
        for path in _destinations(repo, relative):
            if path.is_file():
                hashes[path.relative_to(repo).as_posix()] = _sha256(path)
    manifest["sha256"] = hashes


def _apply_install(
    repo: Path,
    root: Path,
    name: str,
    role_root: Path,
    roles: dict[str, str],
    base_roles: dict[str, Path],
    document,
    packages: list[marketplace.Package],
) -> None:
    section = document["atm-bd"]
    manifests = section["plugins"]
    languages = document["languages"]
    previous = manifests.get(name, {})
    if not isinstance(previous, dict):
        raise TypeError(f"invalid plugin manifest for {name}")
    old_paths = _recorded_paths(previous.get("files"), name)
    planned = _planned_paths(repo, root, name, roles, base_roles, packages)
    _warn_local_edits(repo, planned, [previous, *(languages.get(package.language, {}) for package in packages)])
    plugin_paths = set()
    for plugin_name, manifest in manifests.items():
        if plugin_name != name and isinstance(manifest, dict):
            plugin_paths.update(_recorded_paths(manifest.get("files"), plugin_name))
    other_paths = _language_paths(languages) | plugin_paths
    current = _copy_assets(root, repo, name, role_root, roles, {})
    for package in packages:
        prior = languages.get(package.language, {})
        old = _recorded_paths(prior.get("files"), "") if isinstance(prior, dict) else set()
        files = _copy_language(package, repo)
        _remove_stale(
            repo,
            old - files - current - plugin_paths - _language_paths(languages, package.language),
            files | current | other_paths,
        )
        entry = tomlkit.table()
        for key, value in (
            ("package", package.name),
            ("version", package.version),
            ("url", package.url),
            ("sha", package.sha),
            ("ref", package.ref),
            ("files", sorted(files)),
        ):
            entry[key] = value
        languages[package.language] = entry
        if isinstance(prior, dict) and prior.get("sha") != package.sha:
            print(
                f"{package.name}: {prior.get('version', 'none')} ({prior.get('sha', 'none')}) -> {package.version} ({package.sha})"
            )
        other_paths.update(files)
    _copy_base_roles(repo, current, base_roles)
    _remove_stale(repo, old_paths - current - other_paths, current | other_paths)
    manifest = tomlkit.table()
    manifest["files"] = sorted(current)
    if roles:
        manifest["roles"] = roles
    manifests[name] = manifest
    _record_hashes(repo, manifest, name)
    for package in packages:
        _record_hashes(repo, languages[package.language], "")


def install(name: str, repo: Path, *, rust: bool = False, ref: str | None = None) -> None:
    plugins, skipped = profiles()
    if name not in plugins:
        for error in skipped:
            if error.plugin == name:
                raise error
        raise ValueError(f"unknown plugin {name!r}; available: {', '.join(sorted(plugins))}")
    for error in skipped:
        print(f"warning: {error}", file=sys.stderr)
    profile = plugins[name]
    if not repo.is_dir():
        raise ValueError(f"target repository does not exist: {repo}")
    require_cache()
    root = Path(profile.assets())
    role_root, roles = _role_manifest(profile, name)
    base_roles = _validate_role_destinations(repo, name, role_root, roles)
    selected = _declared_languages(profile, name) | ({"rust"} if rust else set())
    if ref is not None and not selected:
        raise marketplace.MarketplaceError(
            ErrorId.LANGUAGE_UNAVAILABLE,
            "--ref requires --rust or a profile with a declared language",
            "Pass --rust or remove --ref and retry.",
        )
    if not any((root / kind).is_dir() for kind in (*ASSET_KINDS, "formulas")) and not roles:
        raise ValueError(f"plugin {name!r} has no installable assets: {root}")
    if __version__ is None:
        raise ValueError("cannot record installation: atm-bd version is unknown")
    record = repo / ".atm-bd" / "installed.toml"
    original = record.read_bytes() if record.exists() else None
    document = tomlkit.parse(original.decode("utf-8")) if original is not None else tomlkit.document()
    if "atm-bd" not in document:
        document["atm-bd"] = tomlkit.table()
    section = document["atm-bd"]
    section["version"] = __version__
    section["python"] = str(Path(sys.executable).absolute())
    if "plugins" not in section:
        section["plugins"] = tomlkit.table()
    if "languages" not in document:
        document["languages"] = tomlkit.table()
    if not isinstance(section["plugins"], dict) or not isinstance(document["languages"], dict):
        raise TypeError(f"{record} must contain plugin and language manifest tables")
    languages = document["languages"]
    packages = [marketplace.fetch(language, ref, languages.get(language, {})) for language in sorted(selected)]
    try:
        _apply_install(repo, root, name, role_root, roles, base_roles, document, packages)
        refusal = profile.install(repo)
        if refusal is not None:
            raise ValueError(f"{refusal.message()} Fix the cause above, then retry `atm-bd install {name}`.")
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(tomlkit.dumps(document), encoding="utf-8")
        (record.parent / "python").write_text(f"{Path(sys.executable).absolute()}\n", encoding="utf-8")
    except Exception:
        if original is None:
            record.unlink(missing_ok=True)
        else:
            record.write_bytes(original)
        raise
