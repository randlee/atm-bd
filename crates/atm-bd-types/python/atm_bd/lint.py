"""Compare installed profile files to their selected wheel, and report path conflicts."""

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


def _assets(repo: Path, name: str) -> Path:
    selector = runpy.run_path(str(Path(__file__).parent / "skills/atm-beads/scripts/profile-python.py"))["selected"]
    python = selector(repo, name)
    script = (
        "import importlib, importlib.metadata as m, pathlib, sys; "
        "e=next(x for x in m.entry_points(group='atm_bd.plugins') if x.name==sys.argv[1]); "
        "print(pathlib.Path(importlib.import_module(e.value.partition(':')[0]).__file__).parent/'assets')"
    )
    result = subprocess.run([str(python), "-c", script, name], capture_output=True, text=True, check=False)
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
        manifest = tomllib.loads((root / "profile.toml").read_text(encoding="utf-8"))
        base = manifest.get("base")
        if base:
            plugins._copy_tree(root.parent / "bases" / base, repo / ".atm-bd" / base, repo, set(), collect)
    return sources


def _references(repo: Path, paths: dict[str, tuple[Path, str]]) -> tuple[list[str], int]:
    findings, count = [], 0
    patterns = (r"\[[^]\n]+\]\(([^)]+)\)", r"`((?:\.atm-bd|\.claude|\.codex|\.cursor|docs|scripts)/[^`]+)`")
    for rel, source in sorted(paths.items()):
        file = repo / rel
        if not file.is_file() or file.suffix not in {".md", ".j2", ".toml"}:
            continue
        example = False
        for line_no, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("```"):
                if example:
                    example = False
                elif line.strip() in {"```text", "```console"}:
                    example = True
                continue
            if example:
                continue
            matches: list[tuple[str, bool | str]] = [(m.group(1), False) for m in re.finditer(patterns[0], line)]
            matches += [(m.group(1), True) for m in re.finditer(patterns[1], line)]
            if file.suffix in {".j2", ".toml"}:
                for match in re.finditer(r"--template\s+([^\s\"']+)|template\s*=\s*[\"']([^\"']+)[\"']", line):
                    matches.append((match.group(1) or match.group(2), "repo" if match.group(1) else "profile"))
            for value, root_relative in matches:
                value = value.split("#", 1)[0]
                if not value or re.search(r"[<>*$~]|\{\{|^[a-zA-Z][a-zA-Z0-9+.-]*:|^/", value):
                    continue
                root = (
                    repo / ".atm-bd" / source[1]
                    if root_relative == "profile"
                    else repo
                    if root_relative
                    else file.parent
                )
                target = (root / value).resolve()
                if not target.is_relative_to(repo.resolve()):
                    continue
                count += 1
                if not target.exists():
                    relative = target.relative_to(repo.resolve()).as_posix()
                    remedy = (
                        f"run atm-bd install {paths[relative][1]}"
                        if relative in paths
                        else f"fix the reference in {source[0]}"
                    )
                    findings.append(f"{rel}:{line_no}: {value}: not found; {remedy}")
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
    shared = set(section.get("shared", {}).get("files", []))
    out, owners, files = [], {}, {}
    for name in sorted(names):
        try:
            root = _assets(repo, name)
            inventory = _inventory(root, name)
            config = root / "profile.toml"
            base = tomllib.loads(config.read_text()).get("base") if config.is_file() else None
        except (OSError, ValueError, importlib.metadata.PackageNotFoundError) as error:
            out.append(str(error))
            continue
        for rel, source in inventory.items():
            parts = Path(rel).parts
            shared_rel = "/".join(parts[1:]) if parts[0] in plugins.HARNESS_DIRS else rel
            is_shared = shared_rel in shared or bool(base and parts[:2] == (".atm-bd", base))
            if len(parts) > 3 and parts[0] in plugins.HARNESS_DIRS and parts[1:3] == ("skills", name):
                key = (parts[0], *parts[3:])
            elif len(parts) > 2 and parts[0] == ".atm-bd":
                key = (".atm-bd", *parts[2:])
            else:
                key = tuple(parts)
            owner = f"base {parts[1]}" if len(parts) > 2 and parts[0] == ".atm-bd" and parts[1] != name else name
            owners.setdefault(key, []).append((owner, is_shared, source, name))
            files[rel] = (source, name)
            if profile not in (None, name):
                continue
            target = repo / rel
            if not target.is_file():
                out.append(f"{rel}: missing from {name}; run atm-bd install {name}")
            elif target.read_bytes() != source.read_bytes():
                out.append(f"{rel}: differs from {name} wheel; run atm-bd install {name}")
    for key, writers in sorted(owners.items()):
        if len({owner for owner, _, _, _ in writers}) < 2 and len({name for _, _, _, name in writers}) < 2:
            continue
        if profile and profile not in {name for _, _, _, name in writers}:
            continue
        if all(shared for _, shared, _, _ in writers):
            hashes = {name: hashlib.sha256(path.read_bytes()).hexdigest()[:8] for _, _, path, name in writers}
            if len(set(hashes.values())) > 1:
                out.append(
                    f"{'/'.join(key)}: shared copies differ: "
                    + ", ".join(f"{n}={h}" for n, h in sorted(hashes.items()))
                    + "; reinstall with matching versions"
                )
        else:
            out.append(f"{'/'.join(key)}: provided by " + ", ".join(sorted({owner for owner, _, _, _ in writers})))
    refs, count = _references(repo, files)
    if report_count:
        print(f"References checked: {count}", file=sys.stderr)
    return out + refs
