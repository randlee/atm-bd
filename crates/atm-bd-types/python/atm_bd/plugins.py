"""Installed profiles, and the copy of one profile's files into a repository."""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import re
import shutil
import sys
from contextlib import nullcontext
from importlib import resources
from importlib.metadata import distribution, entry_points
from pathlib import Path, PurePosixPath

import tomlkit
import yaml
from atm_bd_types import ErrorId, PhaseProfile, Refusal

from . import __version__, marketplace

HARNESS_DIRS = (".claude", ".codex", ".cursor")
ASSET_KINDS = ("skills", "agents", "references")
RECORD_KINDS = (*ASSET_KINDS, "assets", "roles")


def restore(record: Path, previous: bytes | None) -> None:
    if previous is None:
        record.unlink(missing_ok=True)
    else:
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_bytes(previous)


def _excluded(path: PurePosixPath) -> bool:
    return (
        bool({"diagrams", "tests", "__pycache__"}.intersection(path.parts))
        or path.suffix == ".pyc"
        or any(".local." in part for part in path.parts)
        or path.name == "quality-policy.md"
    )


def _is_policy(destination: Path) -> bool:
    return destination.name == "policy.toml" and destination.parent.parent.name == "skills"


def _copy_file(source, destination, repo, records, origin, source_root, profile, how):
    if (
        destination.name == "registry.yaml"
        and destination.parent.name == "agents"
        and destination.parent.parent.name in HARNESS_DIRS
        and destination.is_file()
    ):
        original = _read_agent_registry(destination, profile)
        incoming = _read_agent_registry(source, profile)
        before = yaml.safe_dump(original, sort_keys=False, allow_unicode=True)
        merged = _merge_agent_registry(original, incoming, source)
        after = yaml.safe_dump(merged, sort_keys=False, allow_unicode=True)
        if before != after:
            destination.write_text(after, encoding="utf-8")
    else:
        shutil.copy2(source, destination)
    records.append(
        {
            "destination": destination.relative_to(repo).as_posix(),
            "origin": origin,
            "source": Path(source).relative_to(source_root).as_posix(),
            "profile": profile,
            "how": how,
            "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
        }
    )
    return destination


class RoleManifestError(ValueError):
    """A typed, actionable plugin role manifest refusal."""

    def __init__(self, plugin: str, manifest: Path, reason: str) -> None:
        self.refusal = Refusal(ErrorId.PLUGIN_UNAVAILABLE, plugin=plugin, reason=reason)
        super().__init__(
            f"{self.refusal.message()} Fix {manifest} or restore the declared role file, "
            f"then retry `atm-bd install {plugin}`."
        )


class AgentRegistryError(ValueError):
    """A typed, actionable agent registry refusal."""

    def __init__(self, plugin: str, reason: str, remedy: str) -> None:
        self.refusal = Refusal(ErrorId.PLUGIN_UNAVAILABLE, plugin=plugin, reason=reason)
        super().__init__(f"{self.refusal.message()}; {remedy}")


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
        parsed[role] = source.absolute()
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
            f"interpreter ({sys.executable}), then run `atm-bd install {name}`. "
            f"Installed profiles: {', '.join(sorted(specs())) or 'none'}."
        )


def _installed_bases(name: str, entry: dict) -> set[str]:
    return {
        parts[1]
        for path in _recorded_paths(entry.get("files"))
        if len(parts := PurePosixPath(path).parts) > 2 and parts[0] == ".atm-bd" and parts[1] != name
    }


class BaseSourceConflict(ValueError):
    """Two installed profile packages supply different bytes for a shared base."""

    code = "BASE_SOURCE_CONFLICT"


def _base_source(name: str, base: str, root: Path, manifests: dict) -> None:
    if not root.is_dir():
        raise ValueError(f"{name}: missing profile base {base}")
    prefix = f".atm-bd/{base}/"
    incoming = {
        prefix + p.relative_to(root).as_posix(): _sha256(p)
        for p in root.rglob("*")
        if p.is_file() and not _excluded(PurePosixPath(p.relative_to(root).as_posix()))
    }
    for peer, entry in manifests.items():
        if peer == name or not isinstance(entry, dict) or base not in _installed_bases(peer, entry):
            continue
        recorded = {p: h for p, h in entry.get("sha256", {}).items() if p.startswith(prefix)}
        difference = next(
            (p for p in sorted(incoming.keys() | recorded.keys()) if incoming.get(p) != recorded.get(p)), None
        )
        if difference and name in manifests:
            peer_spec = specs().get(peer)
            if not peer_spec:
                raise ValueError(
                    f"Cannot upgrade {name} alone: {peer} shares base {base}; matching package unavailable"
                )
            with resources.as_file(resources.files(peer_spec.partition(":")[0]).joinpath("bases", base)) as other:
                peer_files = {
                    prefix + f.relative_to(other).as_posix(): _sha256(f)
                    for f in other.rglob("*")
                    if f.is_file() and not _excluded(PurePosixPath(f.relative_to(other).as_posix()))
                }
            if peer_files != incoming:
                raise ValueError(f"Cannot upgrade {name} alone: {peer} shares base {base}; matching package required")
            continue
        if difference:
            available = specs()
            package = available[name].partition(":")[0]
            other = (available.get(peer) or peer).partition(":")[0]
            raise BaseSourceConflict(
                f"BASE_SOURCE_CONFLICT: {package} and {other} differ at {difference.removeprefix('.atm-bd/')}. Install matching profile packages and retry."
            )


def specs() -> dict[str, str]:
    """Profile name -> `package:Class`: every `atm_bd.plugins` entry point, and the built-in profile."""
    return {**{entry.name: entry.value for entry in entry_points(group="atm_bd.plugins")}, **BUILTIN_PROFILES}


def implementation(name: str, repo: Path | None) -> str | None:
    path = repo / ".atm-bd" / name / f"{name}.toml" if repo is not None else None
    if path is None or not path.is_file():
        return None
    try:
        value = tomlkit.parse(path.read_text(encoding="utf-8")).get("implementation")
        if value is None:
            return None
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*:[A-Za-z_]\w*", value):
            raise ValueError("implementation must be <module>:<Class>")
        return value
    except (OSError, ValueError, TypeError) as error:
        raise ProfileUnavailable(name, f"{path}: {error}") from error


def resolve(name: str, repo: Path | None = None) -> PhaseProfile:
    """Construct the selected profile, honoring a repository implementation override."""
    spec = specs().get(name)
    if spec is None:
        raise ProfileUnavailable(name, "no installed profile has this name")
    override = implementation(name, repo)
    spec = override or spec
    package, _, class_name = spec.partition(":")
    try:
        local = repo / ".atm-bd" / name / (package.replace(".", "/") + ".py") if override and repo else None
        if local is not None and local.is_file():
            key = "_atm_bd_override_" + hashlib.sha256(str(local.resolve()).encode()).hexdigest()
            module_spec = importlib.util.spec_from_file_location(key, local)
            if module_spec is None or module_spec.loader is None:
                raise ImportError(f"cannot load {local}")
            module = importlib.util.module_from_spec(module_spec)
            sys.modules[key] = module
            module_spec.loader.exec_module(module)
        else:
            module = importlib.import_module(package)
        profile = getattr(module, class_name)()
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


def _record_interpreter(directory: Path) -> None:
    ignore = directory / ".gitignore"
    content = ignore.read_text(encoding="utf-8") if ignore.exists() else ""
    if "python" not in content.splitlines():
        ignore.write_text(
            content + ("\n" if content and not content.endswith("\n") else "") + "python\n", encoding="utf-8"
        )
    (directory / "python").write_text(f"{Path(sys.executable).absolute()}\n", encoding="utf-8")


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
    section.pop("python", None)
    record.write_text(tomlkit.dumps(document), encoding="utf-8")
    _record_interpreter(record.parent)


def record_install(repo: Path, name: str, version: str, *, bead_prefix: str) -> None:
    """Record this atm-bd and its interpreter in the repository; every `atm-bd install` ends with it."""
    record = repo / ".atm-bd" / "installed.toml"
    document = tomlkit.parse(record.read_text(encoding="utf-8")) if record.exists() else tomlkit.document()
    section = document.setdefault("atm-bd", tomlkit.table())
    section.pop("bead_prefix", None)
    section["version"] = __version__
    section["bead_prefix"] = bead_prefix
    section.setdefault("plugins", tomlkit.table()).setdefault(name, tomlkit.table())["version"] = version
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(
        re.sub(r"\n+(?=\[(?:languages|atm-bd\.shared)\](?:\n|$))", "\n\n", tomlkit.dumps(document)), encoding="utf-8"
    )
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
        if parts[0] in (*RECORD_KINDS, ".atm-bd", *HARNESS_DIRS):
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


def _read_agent_registry(registry: Path, plugin: str) -> dict:
    if not registry.is_file():
        return {}
    try:
        document = yaml.safe_load(registry.read_text(encoding="utf-8"))
        document = {} if document is None else document
        if not isinstance(document, dict) or not isinstance(document.get("agents", {}), dict):
            raise TypeError("expected an agents mapping")
        return document
    except (OSError, UnicodeError, TypeError, yaml.YAMLError) as error:
        raise AgentRegistryError(
            plugin,
            f"invalid agent registry {registry}: {error}",
            f"fix the YAML at {registry}, then rerun atm-bd install {plugin}",
        ) from error


def _agent_paths(document: dict, root: Path, plugin: str) -> dict[str, Path]:
    registry = root / "agents/registry.yaml"
    paths = {}
    for name, entry in document.get("agents", {}).items():
        value = entry.get("path") if isinstance(entry, dict) else None
        relative = PurePosixPath(value) if isinstance(value, str) else PurePosixPath()
        if (
            not isinstance(value, str)
            or not relative.parts
            or relative.is_absolute()
            or ".." in relative.parts
            or "\\" in value
        ):
            raise AgentRegistryError(
                plugin,
                f"invalid path for agent {name!r} in {registry}: {value!r}",
                f"remove the entry or restore the file, then rerun atm-bd install {plugin}",
            )
        base = root.parent if relative.parts[0] in HARNESS_DIRS else root
        paths[name] = (base / relative).resolve()
    return paths


def _registered_agents(root: Path) -> set[Path]:
    return set(_agent_paths(_read_agent_registry(root / "agents/registry.yaml", "profile"), root, "profile").values())


def _merge_agent_registry(original: dict, incoming: dict, source: Path) -> dict:
    def merge(existing: dict, additions: dict) -> None:
        for key, value in additions.items():
            if isinstance(value, dict) and isinstance(existing.get(key), dict):
                merge(existing[key], value)
            else:
                existing[key] = value

    existing_agents = original.setdefault("agents", {})
    incoming_agents = incoming.pop("agents", {})
    for name, entry in incoming_agents.items():
        value = entry.get("path") if isinstance(entry, dict) else None
        relative = PurePosixPath(value) if isinstance(value, str) else PurePosixPath()
        parts = relative.parts[1:] if relative.parts and relative.parts[0] in HARNESS_DIRS else relative.parts
        installed = bool(parts) and (source.parent.parent.joinpath(*parts)).is_file()
        if name not in existing_agents or installed:
            existing_agents[name] = entry
    merge(original, incoming)
    return original


def _preflight_agent_registries(repo: Path, root: Path, packages: list[marketplace.Package], plugin: str) -> None:
    sources = [root / "agents/registry.yaml"] + [
        package.root / "agents/registry.yaml" for package in packages if "agents/registry.yaml" in package.files
    ]
    planned = {(repo / path).resolve() for path in _planned_paths(repo, root, packages, profile=plugin)}
    for harness in HARNESS_DIRS:
        target = repo / harness
        registry = target / "agents/registry.yaml"
        document = _read_agent_registry(registry, plugin)
        for source in sources:
            if source.is_file():
                document = _merge_agent_registry(document, _read_agent_registry(source, plugin), source)
        for name, path in _agent_paths(document, target, plugin).items():
            if not path.is_file() and path not in planned:
                raise AgentRegistryError(
                    plugin,
                    f"agent {name!r} in {registry} references missing file {path}",
                    f"remove the entry or restore the file, then rerun atm-bd install {plugin}",
                )


def _remove_stale(repo: Path, stale: set[str], protected: set[str], hashes: dict[str, str], force: bool) -> set[str]:
    retained: set[str] = set()
    for relative in sorted(stale):
        if relative == "agents/registry.yaml":
            continue  # shared registry may contain user or other-profile entries
        parts = PurePosixPath(relative).parts
        if parts[0].startswith("."):
            roots = ((repo, repo / parts[0]),)
        else:
            roots = tuple((repo / name, repo / name / parts[0]) for name in HARNESS_DIRS)
        for root, boundary in roots:
            path = root.joinpath(*parts)
            if not path.parent.resolve().is_relative_to(root.resolve()):
                continue
            if path.is_dir() and not path.is_symlink():
                continue
            if any(".local." in part for part in parts) or path.name == "quality-policy.md":
                continue
            if path.is_file() or path.is_symlink():
                relative_path = path.relative_to(repo).as_posix()
                expected = hashes.get(relative_path)
                if not force and (not expected or _sha256(path) != expected):
                    print(f"{relative_path} was edited locally; kept. Use --force to replace or remove it.")
                    retained.add(relative_path)
                    continue
            if parts[0] == "agents" and path.resolve() in _registered_agents(root):
                registry = root / "agents/registry.yaml"
                document = _read_agent_registry(registry, "profile")
                names = [
                    name for name, value in _agent_paths(document, root, "profile").items() if value == path.resolve()
                ]
                if any(document["agents"][name].get("generated_by") != "atm-bd" for name in names):
                    continue
                for name in names:
                    del document["agents"][name]
                registry.write_text(yaml.safe_dump(document, sort_keys=False, allow_unicode=True), encoding="utf-8")
            if path.is_file() or path.is_symlink():
                path.unlink()
                print(f"Deleted {path.relative_to(repo)}")
            _remove_bytecode(path, root, protected)
            _prune_empty(path.parent, boundary)
    return retained


def _copy_tree(
    source: Path, target: Path, root: Path, copied: set[str], copier, skip: frozenset[Path] = frozenset()
) -> None:
    if not source.is_dir():
        return

    def copy_file(source_file: str, destination: str) -> str:
        destination_path = Path(destination)
        result = copier(Path(source_file), destination_path)
        copied.add(destination_path.relative_to(root).as_posix())
        return str(result)

    def skipped(directory: str, names: list[str]) -> list[str]:
        return [name for name in names if _excluded(PurePosixPath(name)) or (Path(directory) / name).resolve() in skip]

    shutil.copytree(source, target, dirs_exist_ok=True, copy_function=copy_file, ignore=skipped)


def _check_agent_registries(repo: Path, preserved: dict[str, str] | None = None) -> None:
    for harness in HARNESS_DIRS:
        root = repo / harness
        path = root / "agents/registry.yaml"
        document = _read_agent_registry(path, "profile")
        registered = _agent_paths(document, root, "profile")
        for agent in registered.values():
            if not agent.is_file():
                raise ValueError(f"registered agent does not exist: {agent}")
        changed = False
        for agent in sorted((root / "agents").rglob("*.md")):
            if agent.resolve() in registered.values():
                continue
            name = agent.stem
            if name in registered:
                name = agent.relative_to(root / "agents").with_suffix("").as_posix()
                if name in registered:
                    raise ValueError(f"duplicate agent name: {agent}")
            entry = {"path": agent.relative_to(root).as_posix(), "generated_by": "atm-bd"}
            text = agent.read_text(encoding="utf-8")
            header = re.match(r"\A---[ \t]*\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.DOTALL)
            version = re.search(r"(?m)^version[ \t]*:[ \t]*['\"]?([^\s'\"#]+)", header.group(1)) if header else None
            if version:
                entry["version"] = version.group(1)
            document.setdefault("agents", {})[name] = entry
            registered[name] = agent.resolve()
            changed = True
        if changed:
            relative = path.relative_to(repo).as_posix()
            if relative in (preserved or {}):
                print(f"{relative} was edited locally; kept. Use --force to replace it.")
            else:
                path.write_text(yaml.safe_dump(document, sort_keys=False, allow_unicode=True), encoding="utf-8")


SHARED_TEMPLATES = Path(__file__).resolve().parent / "templates"
SHARED_SKILL = "atm-beads"


def _copy_skills(
    root: Path, repo: Path, copied: set[str], copier, owner: str | None, excluded: frozenset[Path]
) -> None:
    kinds = {"templates", "formulas", "references", "resources", "steps", "examples", "schemas"}
    for skill in sorted(root.iterdir()) if root.is_dir() else ():
        if not skill.is_dir():
            continue
        dest = repo / ".atm-bd" / (owner or skill.name)
        for kind in sorted(kinds):
            _copy_tree(skill / kind, dest / kind, repo, copied, copier, excluded)
        templates = sorted(skill.glob("*.j2"))
        for source in templates:
            target = dest / "templates" / source.name
            target.parent.mkdir(parents=True, exist_ok=True)
            copier(source, target)
            copied.add(target.relative_to(repo).as_posix())
        skip = (
            frozenset((skill / kind).resolve() for kind in kinds) | frozenset(p.resolve() for p in templates) | excluded
        )
        for harness in HARNESS_DIRS:
            _copy_tree(skill, repo / harness / "skills" / skill.name, repo / harness, copied, copier, skip)


def _copy_assets(root: Path, repo: Path, roles: dict[str, Path], records: list[dict], profile: str, copier) -> set[str]:
    """Install shared profile data once and harness entry points per harness."""
    copied: set[str] = set()
    dist = next((e.dist for e in entry_points(group="atm_bd.plugins") if e.name == profile), None) or distribution(
        "atm-bd"
    )
    origin = f"{dist.metadata['Name']}@{dist.version}"

    def copy_file(source, destination):
        return copier(source, destination, repo, records, origin, root, profile, "copytree")

    role_sources = frozenset(source.resolve() for source in roles.values())
    _copy_skills(root / "skills", repo, copied, copy_file, profile, role_sources)
    for kind in ("formulas", "templates", "references", "resources"):
        _copy_tree(root / kind, repo / ".atm-bd" / profile / kind, repo, copied, copy_file, role_sources)
    for harness in HARNESS_DIRS:
        _copy_tree(root / "agents", repo / harness / "agents", repo / harness, copied, copy_file)
    for source in sorted(set(roles.values())):
        if _excluded(PurePosixPath(source.name)):
            continue
        destination = repo / ".atm-bd" / profile / "roles" / source.name
        if not destination.resolve().is_relative_to(repo.resolve()):
            raise RoleManifestError(
                profile, root / "roles.toml", f"role {source.name!r} destination is outside the repo"
            )
        destination.parent.mkdir(parents=True, exist_ok=True)
        copy_file(source, destination)
        copied.add(destination.relative_to(repo).as_posix())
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


def _copy_language(package: marketplace.Package, repo: Path, records: list[dict], profile: str, copier) -> set[str]:
    copied = set()
    for harness in HARNESS_DIRS:
        root = repo / harness
        for relative in package.files:
            if _excluded(PurePosixPath(relative)):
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
            copier(
                source,
                destination,
                repo,
                records,
                f"{package.name}@{package.version}",
                package.root,
                profile,
                "marketplace",
            )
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
    if parts[0].startswith("."):
        return [repo / relative]
    return [repo / harness / relative for harness in HARNESS_DIRS]


def _planned_paths(
    repo: Path, root: Path, packages: list[marketplace.Package], roles: dict[str, Path] | None = None, profile: str = ""
) -> set[str]:
    planned = set()
    for kind in (*ASSET_KINDS, "formulas"):
        source = root / kind
        if source.is_dir():
            for item in source.rglob("*"):
                if item.is_file() and not _excluded(PurePosixPath(item.relative_to(root).as_posix())):
                    relative = item.relative_to(root).as_posix()
                    if kind == "formulas":  # top-level formulas install under the profile skill
                        relative = f"skills/{profile}/{relative}"
                    planned.update(path.relative_to(repo).as_posix() for path in _destinations(repo, relative))
    for package in packages:
        for relative in package.files:
            if _excluded(PurePosixPath(relative)):
                continue
            planned.update(path.relative_to(repo).as_posix() for path in _destinations(repo, relative))
    for source in (roles or {}).values():
        relative = f"roles/{source.name}"
        planned.update(path.relative_to(repo).as_posix() for path in _destinations(repo, relative))
    return planned


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _record_hashes(
    repo: Path, manifest, preserved: dict[str, str] | None = None, untrusted: set[str] | None = None
) -> None:
    hashes = {}
    for relative in sorted(_recorded_paths(manifest.get("files"))):
        for path in _destinations(repo, relative):
            if path.is_file():
                relative_path = path.relative_to(repo).as_posix()
                if relative_path not in (untrusted or set()):
                    hashes[relative_path] = (preserved or {}).get(relative_path) or _sha256(path)
    manifest["sha256"] = hashes


def _apply_install(
    repo: Path,
    root: Path,
    name: str,
    roles: dict[str, Path],
    document,
    packages: list[marketplace.Package],
    records: list[dict],
    force: bool = False,
    base_source: tuple[str, str, Path] | None = None,
) -> None:
    section = document["atm-bd"]
    manifests = section["plugins"]
    languages = document["languages"]
    previous = manifests.get(name, {})
    if not isinstance(previous, dict):
        raise TypeError(f"invalid plugin manifest for {name}")
    old_paths = _recorded_paths(previous.get("files"))
    hashes: dict[str, str] = {}
    for prior in [previous, *(languages.get(package.language, {}) for package in packages)]:
        if isinstance(prior, dict) and isinstance(prior.get("sha256"), dict):
            hashes.update(prior["sha256"])
    if base_source:
        prefix = f".atm-bd/{base_source[0]}/"
        for prior in manifests.values():
            if isinstance(prior, dict) and isinstance(prior.get("sha256"), dict):
                hashes.update({path: digest for path, digest in prior["sha256"].items() if path.startswith(prefix)})
    shared = section.get("shared", {})
    if isinstance(shared, dict) and isinstance(shared.get("sha256"), dict):
        hashes.update(shared["sha256"])
    preserved: dict[str, str] = {}
    if not force:
        for harness in HARNESS_DIRS:
            relative = f"{harness}/agents/registry.yaml"
            if (
                (expected := hashes.get(relative))
                and (repo / relative).is_file()
                and _sha256(repo / relative) != expected
            ):
                preserved[relative] = expected

    def copy_guard(source, destination, *args):
        if not destination.resolve().is_relative_to(repo.resolve()):
            raise ValueError(f"install destination is outside the repo: {destination}")
        relative = destination.relative_to(repo).as_posix()
        expected = hashes.get(relative)
        if not force and expected and destination.is_file() and _sha256(destination) != expected:
            print(f"{relative} was edited locally; kept. Use --force to replace it.")
            preserved[relative] = expected
            return destination
        return _copy_file(source, destination, *args)

    plugin_paths = set()
    for plugin_name, manifest in manifests.items():
        if plugin_name != name and isinstance(manifest, dict):
            plugin_paths.update(_recorded_paths(manifest.get("files")))
    other_paths = _language_paths(languages) | plugin_paths
    current = _copy_assets(root, repo, roles, records, name, copy_guard)
    if base_source:
        base, package, source = base_source

        def copy_base(src, dst):
            if dst.is_file() and _sha256(src) == _sha256(dst):
                return dst
            return copy_guard(src, dst, repo, records, package, source, name, "profile-base")

        _copy_tree(source, repo / ".atm-bd" / base, repo, current, copy_base)
    for package in packages:
        prior = languages.get(package.language, {})
        old = _recorded_paths(prior.get("files")) if isinstance(prior, dict) else set()
        files = _copy_language(package, repo, records, name, copy_guard)
        retained = _remove_stale(
            repo,
            old - files - current - plugin_paths - _language_paths(languages, package.language),
            files | current | other_paths,
            hashes,
            force,
        )
        files.update(retained)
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
                f"{package.name}: {prior.get('version', 'none')} ({prior.get('sha', 'none')}) -> "
                f"{package.version} ({package.sha})"
            )
        other_paths.update(files)
    retained = _remove_stale(repo, old_paths - current - other_paths, current | other_paths, hashes, force)
    current.update(retained)
    preserved.update({path: hashes[path] for path in retained if path in hashes})
    registries = [repo / harness / "agents/registry.yaml" for harness in HARNESS_DIRS]
    before = {path: path.read_bytes() if path.is_file() else None for path in registries}
    _check_agent_registries(repo, preserved)
    if isinstance(shared, dict) and isinstance(shared.get("sha256"), dict):
        for path in registries:
            relative = path.relative_to(repo).as_posix()
            if path.is_file() and relative not in preserved:
                shared["sha256"][relative] = _sha256(path)
    if "agents/registry.yaml" in old_paths or any(
        path.is_file() and path.read_bytes() != before[path] for path in registries
    ):
        current.add("agents/registry.yaml")
    manifest = tomlkit.table()
    manifest["files"] = sorted(current)
    manifests[name] = manifest
    _record_hashes(repo, manifest, preserved, retained - hashes.keys())
    for package in packages:
        _record_hashes(repo, languages[package.language], preserved)


def install_shared_assets(repo: Path, profile: str, *, force: bool = False) -> None:
    """Install kit entry points per harness and kit data once under .atm-bd."""
    root = Path(__file__).parent
    record = repo / ".atm-bd" / "installed.toml"
    document = tomlkit.parse(record.read_text(encoding="utf-8")) if record.exists() else tomlkit.document()
    section = document.setdefault("atm-bd", tomlkit.table())
    prior = section.get("shared", {})
    hashes = dict(prior.get("sha256", {})) if isinstance(prior, dict) else {}
    old_paths = _recorded_paths(prior.get("files")) if isinstance(prior, dict) else set()
    files, records, preserved = set(), [], {}
    if not force:
        for harness in HARNESS_DIRS:
            relative = f"{harness}/agents/registry.yaml"
            if (
                (expected := hashes.get(relative))
                and (repo / relative).is_file()
                and _sha256(repo / relative) != expected
            ):
                preserved[relative] = expected

    def copy_shared(source, destination):
        if not destination.resolve().is_relative_to(repo.resolve()):
            raise ValueError(f"install destination is outside the repo: {destination}")
        relative = destination.relative_to(repo).as_posix()
        expected = hashes.get(relative)
        if not force and expected and destination.is_file() and _sha256(destination) != expected:
            print(f"{relative} was edited locally; kept. Use --force to replace it.")
            preserved[relative] = expected
            return destination
        return _copy_file(source, destination, repo, records, f"atm-bd@{__version__}", root, profile, "copytree")

    _copy_skills(root / "skills", repo, files, copy_shared, None, frozenset())
    _copy_tree(SHARED_TEMPLATES, repo / ".atm-bd" / SHARED_SKILL / "templates", repo, files, copy_shared)
    for harness in HARNESS_DIRS:
        _copy_tree(root / "agents", repo / harness / "agents", repo / harness, files, copy_shared)
    retained = _remove_stale(repo, old_paths - files, files, hashes, force)
    files.update(retained)
    preserved.update({path: hashes[path] for path in retained if path in hashes})
    _check_agent_registries(repo, preserved)
    if any((repo / harness / "agents/registry.yaml").is_file() for harness in HARNESS_DIRS):
        files.add("agents/registry.yaml")
    shared = tomlkit.table()
    shared["origin"] = f"atm-bd@{__version__}"
    shared["files"] = sorted(files)
    _record_hashes(repo, shared, preserved, retained - hashes.keys())
    section["shared"] = shared
    # The shared registry merge above rewrites each harness registry.yaml after
    # the profile install recorded its hash; refresh those records so doctor
    # does not report a fresh install as locally modified.
    for manifest in [*section.get("plugins", {}).values(), *document.get("languages", {}).values()]:
        recorded = manifest.get("sha256") if isinstance(manifest, dict) else None
        if not isinstance(recorded, dict):
            continue
        for harness in HARNESS_DIRS:
            relative = f"{harness}/agents/registry.yaml"
            if relative in recorded and relative not in preserved and (repo / relative).is_file():
                recorded[relative] = _sha256(repo / relative)
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(tomlkit.dumps(document), encoding="utf-8")


def install(name: str, repo: Path, *, rust: bool = False, ref: str | None = None, force: bool = False) -> None:
    """Copy the profile's files into `repo` and record them in `.atm-bd/installed.toml`."""
    plugins = registry()
    if name not in plugins:
        raise ValueError(f"unknown plugin {name!r}; available: {', '.join(sorted(plugins))}")
    if not repo.is_dir():
        raise ValueError(f"target repository does not exist: {repo}")
    root = plugins[name]
    roles = _role_manifest(root, name)
    if any("quality-mgr" in role or "quality-mgr" in path.name for role, path in roles.items()):
        policy = repo / ".claude" / "project" / "quality-policy.md"
        if not policy.is_file():
            print(f"Missing quality policy: {policy}")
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
    section.pop("python", None)
    if "plugins" not in section:
        section["plugins"] = tomlkit.table()
    if "languages" not in document:
        document["languages"] = tomlkit.table()
    if not isinstance(section["plugins"], dict) or not isinstance(document["languages"], dict):
        raise TypeError(f"{record} must contain plugin and language manifest tables")
    profile_path = root / "profile.toml"
    profile = tomlkit.parse(profile_path.read_text(encoding="utf-8")) if profile_path.is_file() else {}
    base = profile.get("base")
    if base is not None and (not isinstance(base, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", base)):
        raise ValueError(f"{profile_path}: invalid profile base name")
    if base == name:
        raise ValueError(f"{profile_path}: a profile base must have a different name from its profile")
    package = specs()[name].partition(":")[0] if base else ""
    resource = resources.as_file(resources.files(package).joinpath("bases", base)) if base else nullcontext(None)
    languages = document["languages"]
    packages = [marketplace.fetch(language, ref, languages.get(language, {})) for language in sorted(selected)]
    _preflight_agent_registries(repo, root, packages, name)
    copies: list[dict] = []
    try:
        with resource as base_root:
            if base and base_root is not None:
                _base_source(name, base, base_root, section["plugins"])
            _apply_install(
                repo,
                root,
                name,
                roles,
                document,
                packages,
                copies,
                force,
                (base, package, base_root) if base and base_root else None,
            )
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(tomlkit.dumps(document), encoding="utf-8")
        _record_interpreter(record.parent)
    except Exception:
        restore(record, original)
        raise
