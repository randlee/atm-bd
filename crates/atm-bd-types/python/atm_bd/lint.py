import hashlib
import importlib.metadata
import re
import runpy
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from . import plugins

_REMEDIES = {".claude/project/quality-policy.md": "add .claude/project/quality-policy.md (the repo's quality policy)"}


def _assets(repo: Path, name: str) -> Path:
    python = runpy.run_path(str(Path(__file__).parent / "skills/atm-beads/scripts/profile-python.py"))["selected"](
        repo, name
    )
    script = (
        "import importlib, importlib.metadata as m, pathlib, sys; "
        "e=next(x for x in m.entry_points(group='atm_bd.plugins') if x.name==sys.argv[1]); "
        "print(pathlib.Path(importlib.import_module(e.value.partition(':')[0]).__file__).parent/'assets')"
    )
    result = subprocess.run([str(python), "-Ic", script, name], capture_output=True, text=True, check=False)
    if result.returncode:
        raise ValueError(f"PROFILE_ENVIRONMENT_INVALID: {name}: {result.stderr.strip()}; run atm-bd install {name}")
    return Path(result.stdout.strip())


def _inventory(root: Path, name: str) -> dict[str, Path]:
    sources = {}
    with tempfile.TemporaryDirectory(prefix="atm-bd-lint-") as temporary:
        repo = Path(temporary)

        def collect(source, destination, *_args):
            sources[destination.relative_to(repo).as_posix()] = source
            return destination

        plugins._copy_assets(root, repo, plugins._role_manifest(root, name), [], name, collect)
        kit = root.parent.parent / "atm_bd"
        plugins._copy_skills(kit / "skills", repo, set(), collect, None, frozenset())
        plugins._copy_tree(kit / "templates", repo / ".atm-bd/atm-beads/templates", repo, set(), collect)
        if base := tomllib.loads((root / "profile.toml").read_text(encoding="utf-8")).get("base"):
            plugins._copy_tree(root.parent / "bases" / base, repo / ".atm-bd" / base, repo, set(), collect)
    return sources


def _references(repo: Path, paths: dict[str, tuple[Path, str]], names: set[str] | None = None) -> tuple[list[str], int]:
    findings, count = [], 0
    patterns = (r"\[[^]\n]+\]\(([^)]+)\)", r"`((?:\.atm-bd|\.claude|\.codex|\.cursor|<harness>|docs|scripts)/[^`]+)`")
    for rel, source in sorted(paths.items()):
        file = repo / rel
        if not file.is_file() or file.suffix not in {".md", ".j2", ".toml"}:
            continue
        example = False
        for line_no, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("```"):
                example = not example and line.strip() in {"```text", "```console"}
                continue
            if example:
                continue
            matches: list[tuple[str, bool | str]] = [(m.group(1), False) for m in re.finditer(patterns[0], line)]
            matches += [(m.group(1), True) for m in re.finditer(patterns[1], line)]
            if file.suffix in {".j2", ".toml"}:
                for match in re.finditer(r"--template\s+([^\s\"']+)|template\s*=\s*[\"']([^\"']+)[\"']", line):
                    matches.append((match.group(1) or match.group(2), True if match.group(1) else "profile"))
            if rel.startswith(".atm-bd/"):
                matches = [
                    (value.replace("<harness>", harness), True) if value.startswith("<harness>/") else (value, root)
                    for value, root in matches
                    for harness in (plugins.HARNESS_DIRS if value.startswith("<harness>/") else ("",))
                ]
            for value, root_relative in matches:
                value = value.split("#", 1)[0]
                harness = rel.split("/", 1)[0]
                root_relative = True if value.startswith("<harness>/") else root_relative
                if "<harness>" in value and harness not in plugins.HARNESS_DIRS:
                    findings.append(f"HARNESS_UNKNOWN: {rel}:{line_no}: {value}; fix reference in {source[0]}")
                    continue
                value = value.replace("<harness>", harness)
                if not value or re.search(r"[<>*$~]|\{\{|^[a-zA-Z][a-zA-Z0-9+.-]*:|^/", value.replace("<profile>", "")):
                    continue
                root = {"profile": repo / ".atm-bd" / source[1], True: repo, False: file.parent}[root_relative]
                expansions = sorted(names or ()) if "<profile>" in value else ("",)
                for name in expansions:
                    expanded = value.replace("<profile>", name)
                    if not (target := (root / expanded).resolve()).is_relative_to(repo.resolve()):
                        continue
                    count += 1
                    if not target.exists():
                        owner = paths.get(target.relative_to(repo.resolve()).as_posix())
                        fallback = f"run atm-bd install {owner[1]}" if owner else f"fix the reference in {source[0]}"
                        remedy = _REMEDIES.get(expanded, fallback)
                        findings.append(f"REFERENCE_NOT_FOUND:\n{rel}:{line_no}: {expanded}: not found; {remedy}")
    return findings, count


def lint(repo: Path, profile: str | None = None, *, report_count: bool = False) -> list[str]:
    record = repo / ".atm-bd/installed.toml"
    section = tomllib.loads(record.read_text()).get("atm-bd", {}) if record.is_file() else {}
    names = set(section.get("plugins", {}))
    if not names:
        names = {
            path.parent.name
            for harness in plugins.HARNESS_DIRS
            for path in (repo / harness / "skills").glob("*/SKILL.md")
            if (repo / ".atm-bd" / path.parent.name).is_dir()
        }
    if profile and profile not in names:
        return [f"PROFILE_NOT_INSTALLED: {profile}; run atm-bd install {profile}"]
    out, owners, files = [], {}, {}
    for name in sorted(names):
        try:
            inventory = _inventory(_assets(repo, name), name)
        except (OSError, ValueError, importlib.metadata.PackageNotFoundError) as error:
            out.append(str(error))
            continue
        pour = f".atm-bd/{name}/resources/pour.md"
        if any(rel.endswith("/skills/atm-beads/SKILL.md") for rel in inventory) and not (repo / pour).is_file():
            action = "run atm-bd install {}" if pour in inventory else "add resources/pour.md to the {} profile wheel"
            out.append(f"POUR_FILE_MISSING: {name}: {pour} not found; {action.format(name)}")
        for rel, source in inventory.items():
            owners.setdefault(rel, []).append((name, source))
            files[rel] = (source, name)
    for rel, writers in sorted(owners.items()):
        if profile and profile not in {name for name, _ in writers}:
            continue
        if len(writers) > 1 and len({source.read_bytes() for _, source in writers}) > 1:
            hashes = {name: hashlib.sha256(source.read_bytes()).hexdigest()[:8] for name, source in writers}
            detail = ", ".join(f"{name}={digest}" for name, digest in sorted(hashes.items()))
            out.append(f"{rel}: shared copies differ: {detail}; reinstall with matching versions")
            continue
        name, source = next(((name, source) for name, source in writers if name == profile), writers[0])
        target = repo / rel
        if not target.is_file():
            out.append(f"{rel}: missing from {name}; run atm-bd install {name}")
        elif target.read_bytes() != source.read_bytes():
            out.append(f"{rel}: differs from {name} wheel; run atm-bd install {name}")
    refs, count = _references(repo, files, names)
    if report_count:
        print(f"References checked: {count}", file=sys.stderr)
    return out + refs
