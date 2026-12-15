"""Check installed profile files and references against their install record."""

import hashlib
import re
import sys
import tomllib
from pathlib import Path

from . import plugins, requirements
from .cron_collect import resolve_template


def _installed_reference(repo: Path, value: str, paths: set[str]) -> Path | None:
    suffix = "/references/" + value.removeprefix("references/")
    for relative in sorted(paths):
        parts = Path(relative).parts
        if relative.endswith(suffix) and len(parts) > 3 and parts[1] == "skills":
            target = resolve_template(repo / parts[0] / "skills" / parts[2], value)
            if target is not None and target.relative_to(repo.resolve()).as_posix() in paths:
                return target
    return None


def _references(
    repo: Path,
    paths: dict[str, tuple[Path, str]],
    names: set[str] | None = None,
    known_paths: set[str] | None = None,
    tables=(),
    missing=(),
) -> tuple[list[str], int]:
    findings, count = [], 0
    remedies = {item["path"]: item["remedy"] for item in missing}
    names = names or {owner for _, owner in paths.values()} - {"atm-bd"}
    patterns = (r"\[[^]\n]+\]\(([^)]+)\)", r"`((?:\.atm-bd|\.claude|\.codex|\.cursor|<harness>|docs|scripts)/[^`]+)`")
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
            matches += [
                (m.group(1).split()[0], True) for m in re.finditer(patterns[1], line) if " ~ " not in m.group(1)
            ]
            if file.suffix in {".j2", ".toml"}:
                for match in re.finditer(r"--template\s+([^\s\"']+)|template\s*=\s*[\"']([^\"']+)[\"']", line):
                    value = match.group(1) or match.group(2)
                    matches.append((value, "profile" if match.group(2) or value.startswith("templates/") else True))
            for value, root_relative in matches:
                value = value.split("#", 1)[0]
                harness_root = rel.split("/", 1)[0]
                token = value.startswith("<harness>/")
                if token:
                    root_relative = True
                if token and harness_root not in (*plugins.HARNESS_DIRS, ".atm-bd"):
                    findings.append(f"HARNESS_UNKNOWN: {rel}:{line_no}: {value}; fix reference in {source[0]}")
                    continue
                harnesses = plugins.HARNESS_DIRS if token and harness_root == ".atm-bd" else (harness_root,)
                profile_harness = harness_root if harness_root in plugins.HARNESS_DIRS else ".claude"
                for harness in harnesses:
                    harness_value = value.replace("<harness>", harness)
                    profile_root = repo / ".atm-bd" / source[1]
                    if root_relative == "profile" and harness_value.startswith("references/"):
                        profile_root = repo / profile_harness / "skills" / source[1]
                    elif root_relative == "profile" and harness_value.startswith(
                        (".atm-bd/", ".claude/", ".codex/", ".cursor/", "docs/", "scripts/")
                    ):
                        profile_root = repo
                    root = {"profile": profile_root, True: repo, False: file.parent}[root_relative]
                    if root_relative is False and harness_value.startswith("roles/"):
                        root = repo / ".atm-bd" / source[1]
                    expansions = sorted(names) if "<profile>" in harness_value else ("",)
                    for name in expansions:
                        expanded = harness_value.replace("<profile>", name)
                        if (
                            "<profile>" in expanded
                            or not expanded
                            or re.search(r"[<>*$~]|\{\{|^[a-zA-Z][a-zA-Z0-9+.-]*:|^/", expanded)
                        ):
                            continue
                        target = resolve_template(root, expanded)
                        parts = Path(rel).parts
                        skill = (
                            parts[2]
                            if len(parts) > 2 and parts[0] in plugins.HARNESS_DIRS and parts[1] == "skills"
                            else source[1]
                        )
                        if root_relative is False and (target is None or not target.exists()):
                            roots = (
                                [repo / parts[0] / "skills" / skill, repo]
                                if parts and parts[0] in plugins.HARNESS_DIRS
                                else [repo]
                            )
                            target = next(
                                (
                                    candidate
                                    for base in roots
                                    if (candidate := resolve_template(base, expanded)) and candidate.exists()
                                ),
                                target,
                            )
                        if known_paths and root_relative == "profile" and expanded.startswith("references/"):
                            target = _installed_reference(repo, expanded, known_paths) or target
                        if target is None:
                            continue
                        count += 1
                        relative = target.relative_to(repo.resolve()).as_posix()
                        if not target.exists() and not requirements.runtime(tables, skill, expanded):
                            owner = paths.get(relative)
                            fallback = (
                                f"run atm-bd install {owner[1]}" if owner else f"fix the reference in {source[0]}"
                            )
                            remedy = remedies.get(expanded, fallback)
                            kind = "REQUIREMENT_FILE_MISSING" if expanded in remedies else "REFERENCE_NOT_FOUND"
                            findings.append(f"{kind}:\n{rel}:{line_no}: {expanded}: not found; {remedy}")
    return findings, count


def _installed_files(
    repo: Path, profile: str | None = None, *, include_shared: bool = True, section: dict | None = None
) -> dict[str, list[tuple[Path, str, str]]]:
    record = repo / ".atm-bd/installed.toml"
    if not record.is_file():
        return {}
    if section is None:
        section = tomllib.loads(record.read_text(encoding="utf-8")).get("atm-bd", {})
    section = section or {}
    entries = list(section.get("plugins", {}).items())
    if include_shared:
        entries.append(("atm-bd", section.get("shared", {})))
    files: dict[str, list[tuple[Path, str, str]]] = {}
    for name, entry in entries:
        if profile and name not in {profile, "atm-bd"}:
            continue
        for relative, digest in entry.get("sha256", {}).items():
            if relative.startswith(".atm-bd/") or Path(relative).parts[0] in plugins.HARNESS_DIRS:
                files.setdefault(relative, []).append((repo / relative, name, digest))
    return files


def lint(repo: Path, profile: str | None = None, *, report_count: bool = False) -> list[str]:
    record = repo / ".atm-bd/installed.toml"
    section = tomllib.loads(record.read_text()).get("atm-bd", {}) if record.is_file() else {}
    installed = _installed_files(repo, profile, section=section)
    all_installed = _installed_files(repo, section=section)
    if not installed and (profile or not (repo / ".atm-bd/installed.toml").is_file()):
        return [f"PROFILE_NOT_INSTALLED: {profile or 'no profiles'}; run atm-bd install {profile or '<profile>'}"]
    out = []
    for rel, writers in sorted(installed.items()):
        if len(writers) > 1 and len({digest for _, _, digest in writers}) > 1:
            hashes = {name: digest[:8] for _, name, digest in writers}
            out.append(
                f"{rel}: shared copies differ: "
                + ", ".join(f"{name}={digest}" for name, digest in sorted(hashes.items()))
                + "; reinstall with matching versions"
            )
            continue
        target, name, digest = writers[0]
        if not target.is_file():
            out.append(f"{rel}: missing from {name}; run atm-bd install {name}")
        elif hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            out.append(f"{rel}: differs from {name} wheel; run atm-bd install {name}")
    references = {r: w[0][:2] for r, w in installed.items() if r.split("/")[0] in (".atm-bd", *plugins.HARNESS_DIRS)}
    names = {owner for writers in all_installed.values() for _, owner, _ in writers} - {"atm-bd"}
    known_paths = {relative for relative, writers in all_installed.items() if writers[0][0].is_file()}
    tables = requirements.installed(repo, plugins.HARNESS_DIRS)
    missing = requirements.required_files(repo, tables, owners=section.get("plugins", {}))
    out.extend(item["diagnostic"] for item in missing)
    refs, count = _references(repo, references, names, known_paths, tables, missing)
    for name in names if any(rel.endswith("/skills/atm-beads/SKILL.md") for rel in all_installed) else ():
        if profile in (None, name) and not (repo / (pour := f".atm-bd/{name}/resources/pour.md")).is_file():
            remedy = (
                "run atm-bd install {}" if pour in all_installed else "add resources/pour.md to the {} profile wheel"
            )
            out.append(f"POUR_FILE_MISSING: {name}: {pour} not found; {remedy.format(name)}")
    if report_count:
        print(f"References checked: {count}", file=sys.stderr)
    return out + refs
