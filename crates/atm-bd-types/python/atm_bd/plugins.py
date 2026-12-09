"""Installed profiles, and the copy of one profile's files into a repository."""

from __future__ import annotations

import hashlib
import html
import importlib
import json
import re
import shutil
import sys
from importlib.metadata import entry_points
from pathlib import Path, PurePosixPath

import tomlkit
from atm_bd_types import ErrorId, PhaseProfile, Refusal

from . import __version__, marketplace

HARNESS_DIRS = (".claude", ".codex", ".cursor")
ASSET_KINDS = ("skills", "agents", "references")
RECORD_KINDS = (*ASSET_KINDS, "assets")


def _copy_file(
    source: Path, destination: Path, repo: Path, records: list[dict], origin: str,
    source_root: Path, profile: str, how: str,
) -> str:
    result = shutil.copy2(source, destination)
    records.append({"destination": destination.relative_to(repo).as_posix(), "origin": origin,
                    "source": source.relative_to(source_root).as_posix(), "profile": profile,
                    "how": how, "sha256": hashlib.sha256(destination.read_bytes()).hexdigest()})
    return result


def _report_rows(records: list[dict]) -> list[dict]:
    destinations = {}
    for record in records:
        key = (record["origin"], record["sha256"])
        destinations.setdefault(record["destination"], {}).setdefault(key, []).append(record)
    rows = []
    for destination, copies in destinations.items():
        profiles = {item["profile"] for items in copies.values() for item in items}
        status = "COLLISION" if len(copies) > 1 else "SHARED" if len(profiles) > 1 else "SINGLE"
        items = [item for group in copies.values() for item in group]
        rows.append({"destination": destination,
                     "origin": ", ".join(sorted({item["origin"] for item in items})),
                     "source": ", ".join(sorted({item["source"] for item in items})),
                     "profiles": sorted({item["profile"] for item in items}),
                     "how": ", ".join(sorted({item["how"] for item in items})),
                     "sha256": ", ".join(sorted({item["sha256"] for item in items})), "status": status})
    return sorted(rows, key=lambda row: (row["status"] != "COLLISION", row["destination"], row["origin"]))


def _write_install_report(records: list[dict], path: Path) -> None:
    sections = []
    for row in _report_rows(records):
        cells = (row["destination"], row["origin"], row["source"], ", ".join(row["profiles"]), row["how"], row["status"])
        body = "".join(f"<td>{html.escape(value)}</td>" for value in cells)
        headings = "".join(f"<th>{label}</th>" for label in
                            ("Destination", "Origin", "Source path", "Profile(s)", "Produced by", "Status"))
        sections.append(f'<details><summary>{html.escape(row["destination"])} — {row["status"]}</summary>'
                        f'<table><thead><tr>{headings}</tr></thead><tr>{body}</tr></table></details>')
    content = ('<!doctype html><meta charset="utf-8"><title>atm-bd install report</title>'
               '<style>body{font:14px sans-serif}details{margin:.4em}table{border-collapse:collapse}td{border:1px solid #aaa;padding:.3em}</style>'
               '<h1>atm-bd install report</h1><p>Destination tree and copy records</p>' + "".join(sections))
    path.write_text(content, encoding="utf-8")


def _origin(name: str, root: Path) -> str:
    manifest = root / "pyproject.toml"
    try:
        project = tomlkit.parse(manifest.read_text(encoding="utf-8")).get("project", {})
        name, version = project.get("name", name), project.get("version")
    except (OSError, UnicodeError, ValueError, AttributeError):
        version = None
    if not manifest.is_file() and name == "atm-bd-lite":
        name = "atm-bd"
    return f"{name}@{version or __version__ or 'unknown'}"


class RoleManifestError(ValueError):
    """A typed, actionable plugin role manifest refusal."""

    def __init__(self, plugin: str, manifest: Path, reason: str) -> None:
        self.refusal = Refusal(ErrorId.PLUGIN_UNAVAILABLE, plugin=plugin, reason=reason)
        super().__init__(
            f"{self.refusal.message()} Fix {manifest} or restore the declared role file, "
            f"then retry `atm-bd install {plugin}`."
        )


def _role_manifest(base: Path, name: str) -> dict[str, Path]:
    """Read the optional role map at the package's assets/roles.toml, its only location: role -> absolute file path."""
    manifest = base / "roles.toml"
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name) or name in {".", ".."}:
        raise RoleManifestError(name, manifest, "invalid plugin name for role directory")
    if not manifest.exists() and not manifest.is_symlink():
        return {}
    try:
        document = tomlkit.parse(manifest.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as error:
        raise RoleManifestError(name, manifest, f"cannot read roles.toml: {error}") from error
    roles = document.get("roles", {})
    if not isinstance(roles, dict):
        raise RoleManifestError(name, manifest, "roles.toml needs a [roles] table")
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
        parsed[role] = source.resolve()
    return parsed


def role_files(name: str) -> dict[str, Path]:
    """Role -> the absolute path of its file in profile `name`'s installed package, from its roles.toml [roles]."""
    root = registry().get(name)
    return {} if root is None else _role_manifest(root, name)


BUILTIN_PROFILES = {"atm-bd-lite": "atm_bd_lite:PhaseProfile"}
PROFILE_METHODS = ("install", "start", "stop", "validate", "cron", "queues", "console", "session_context")


class ProfileUnavailable(ValueError):
    """The named profile is not installed in this interpreter, or its class is unusable."""

    def __init__(self, name: str, reason: str) -> None:
        self.refusal = Refusal(ErrorId.PLUGIN_UNAVAILABLE, plugin=name, reason=reason)
        super().__init__(
            f"{self.refusal.message()} Install the package that provides the {name} profile into this "
            f"interpreter ({sys.executable}), then run `atm-bd install {name}`."
        )


def specs() -> dict[str, str]:
    """Profile name -> `package:Class`: every `atm_bd.plugins` entry point, and the built-in profile."""
    return {**{entry.name: entry.value for entry in entry_points(group="atm_bd.plugins")}, **BUILTIN_PROFILES}


def resolve(name: str) -> PhaseProfile:
    """Construct the installed profile `name`, the value of a phase file's `profile = "<name>"`."""
    spec = specs().get(name)
    if spec is None:
        raise ProfileUnavailable(name, "no installed profile has this name")
    package, _, class_name = spec.partition(":")
    try:
        profile = getattr(importlib.import_module(package), class_name)()
    except Exception as error:
        raise ProfileUnavailable(name, f"{spec}: {type(error).__name__}: {error}") from error
    missing = [method for method in PROFILE_METHODS if not callable(getattr(profile, method, None))]
    if missing:
        raise ProfileUnavailable(name, f"{spec} lacks {', '.join(missing)}; subclass atm_bd.profile.CoreProfile")
    return profile


def registry() -> dict[str, Path]:
    """Profile name -> its files: the `assets` directory of the package that provides the profile."""
    roots = {}
    for name, spec in specs().items():
        try:
            module = importlib.import_module(spec.partition(":")[0])
        except ImportError:
            continue
        roots[name] = Path(str(module.__file__)).parent / "assets"
    return roots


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


def record_install(repo: Path) -> None:
    """Record this atm-bd and its interpreter in the repository; every `atm-bd install` ends with it."""
    record = repo / ".atm-bd" / "installed.toml"
    document = tomlkit.parse(record.read_text(encoding="utf-8")) if record.exists() else tomlkit.document()
    document.setdefault("atm-bd", tomlkit.table())["version"] = __version__
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(tomlkit.dumps(document), encoding="utf-8")
    record_python(repo)


def _recorded_paths(value: object) -> set[str]:
    """Accept only relative asset paths."""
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
        if parts[0] in (*RECORD_KINDS, "formulas"):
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


def _copy_tree(source: Path, target: Path, root: Path, copied: set[str], repo: Path, source_root: Path,
               records: list[dict], origin: str, profile: str, skip: frozenset[Path] = frozenset()) -> None:
    if not source.is_dir():
        return

    def copy_file(source_file: str, destination: str) -> str:
        source_path, destination_path = Path(source_file), Path(destination)
        result = _copy_file(source_path, destination_path, repo, records, origin, source_root, profile, "copytree")
        copied.add(destination_path.relative_to(root).as_posix())
        return result

    def skipped(directory: str, names: list[str]) -> list[str]:
        return [name for name in names if name in {"diagrams", "tests"} or (Path(directory) / name).resolve() in skip]

    shutil.copytree(source, target, dirs_exist_ok=True, copy_function=copy_file, ignore=skipped)


def _copy_assets(root: Path, repo: Path, roles: frozenset[Path], records: list[dict], profile: str) -> set[str]:
    """Copy the profile's assets into each harness; its role files stay in the installed package."""
    copied: set[str] = set()
    for harness in HARNESS_DIRS:
        target = repo / harness
        for kind in ASSET_KINDS:
            _copy_tree(root / kind, target / kind, target, copied, repo, root, records, _origin(profile, root), profile, roles)
    _copy_tree(root / "formulas", repo / ".beads/formulas", repo / ".beads", copied, repo, root, records,
               _origin(profile, root), profile, roles)
    return copied


def _declared_languages(root: Path, name: str) -> set[str]:
    path = root / "roles.toml"
    if not path.exists():
        return set()
    document = tomlkit.parse(path.read_text(encoding="utf-8"))
    languages = document.get("languages", [])
    if not isinstance(languages, list) or any(not isinstance(item, str) or not item for item in languages):
        raise RoleManifestError(name, path, "languages must be an array of nonempty strings")
    return set(languages)


def _copy_language(package: marketplace.Package, repo: Path, records: list[dict], profile: str) -> set[str]:
    copied = set()
    for harness in HARNESS_DIRS:
        root = repo / harness
        for relative in package.files:
            if {"diagrams", "tests"}.intersection(PurePosixPath(relative).parts):
                continue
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
            _copy_file(source, destination, repo, records, f"{package.name}@{package.version}", package.root,
                       profile, "marketplace")
            copied.add(relative)
    return copied


def _language_paths(languages: dict, exclude: str | None = None) -> set[str]:
    paths = set()
    for name, manifest in languages.items():
        if name != exclude and isinstance(manifest, dict):
            paths.update(_recorded_paths(manifest.get("files")))
    return paths


def _destinations(repo: Path, relative: str) -> list[Path]:
    parts = PurePosixPath(relative).parts
    if parts[0] == "formulas":
        return [repo / ".beads" / relative]
    if parts[0].startswith("."):
        return [repo / relative]
    return [repo / harness / relative for harness in HARNESS_DIRS]


def _planned_paths(repo: Path, root: Path, packages: list[marketplace.Package]) -> set[str]:
    planned = set()
    for kind in (*ASSET_KINDS, "formulas"):
        source = root / kind
        if source.is_dir():
            for item in source.rglob("*"):
                if item.is_file() and not {"diagrams", "tests"}.intersection(item.relative_to(root).parts):
                    relative = item.relative_to(root).as_posix()
                    planned.update(path.relative_to(repo).as_posix() for path in _destinations(repo, relative))
    for package in packages:
        for relative in package.files:
            if {"diagrams", "tests"}.intersection(PurePosixPath(relative).parts):
                continue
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


def _record_hashes(repo: Path, manifest) -> None:
    hashes = {}
    for relative in sorted(_recorded_paths(manifest.get("files"))):
        for path in _destinations(repo, relative):
            if path.is_file():
                hashes[path.relative_to(repo).as_posix()] = _sha256(path)
    manifest["sha256"] = hashes


def _apply_install(
    repo: Path, root: Path, name: str, roles: frozenset[Path], document, packages: list[marketplace.Package],
    records: list[dict],
) -> None:
    section = document["atm-bd"]
    manifests = section["plugins"]
    languages = document["languages"]
    previous = manifests.get(name, {})
    if not isinstance(previous, dict):
        raise TypeError(f"invalid plugin manifest for {name}")
    old_paths = _recorded_paths(previous.get("files"))
    planned = _planned_paths(repo, root, packages)
    _warn_local_edits(repo, planned, [previous, *(languages.get(package.language, {}) for package in packages)])
    plugin_paths = set()
    for plugin_name, manifest in manifests.items():
        if plugin_name != name and isinstance(manifest, dict):
            plugin_paths.update(_recorded_paths(manifest.get("files")))
    other_paths = _language_paths(languages) | plugin_paths
    current = _copy_assets(root, repo, roles, records, name)
    for package in packages:
        prior = languages.get(package.language, {})
        old = _recorded_paths(prior.get("files")) if isinstance(prior, dict) else set()
        files = _copy_language(package, repo, records, name)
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
    _remove_stale(repo, old_paths - current - other_paths, current | other_paths)
    manifest = tomlkit.table()
    manifest["files"] = sorted(current)
    manifests[name] = manifest
    _record_hashes(repo, manifest)
    for package in packages:
        _record_hashes(repo, languages[package.language])


def install(name: str, repo: Path, *, rust: bool = False, ref: str | None = None) -> None:
    """Copy the profile's files into `repo` and record them in `.atm-bd/installed.toml`."""
    plugins = registry()
    if name not in plugins:
        raise ValueError(f"unknown plugin {name!r}; available: {', '.join(sorted(plugins))}")
    if not repo.is_dir():
        raise ValueError(f"target repository does not exist: {repo}")
    root = plugins[name]
    roles = _role_manifest(root, name)
    selected = _declared_languages(root, name) | ({"rust"} if rust else set())
    if ref is not None and not selected:
        raise marketplace.MarketplaceError(
            ErrorId.LANGUAGE_UNAVAILABLE,
            "--ref requires --rust or a profile with a declared language",
            "Pass --rust or remove --ref and retry.",
        )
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
    copies: list[dict] = []
    try:
        _apply_install(repo, root, name, frozenset(roles.values()), document, packages, copies)
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(tomlkit.dumps(document), encoding="utf-8")
        (record.parent / "python").write_text(f"{Path(sys.executable).absolute()}\n", encoding="utf-8")
        manifest_path = record.parent / "install-records.json"
        try:
            prior_copies = json.loads(manifest_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            prior_copies = []
        copies = [item for item in prior_copies if item.get("profile") != name] + copies
        manifest_path.write_text(json.dumps(copies, indent=2) + "\n", encoding="utf-8")
        _write_install_report(copies, record.parent / "install-report.html")
    except Exception:
        if original is None:
            record.unlink(missing_ok=True)
        else:
            record.write_bytes(original)
        raise
