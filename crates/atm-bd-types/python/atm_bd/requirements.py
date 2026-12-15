"""Read requirements declared by skills and evaluate them in a repository."""

import fnmatch
import tomllib
from pathlib import Path

from atm_bd_types._native import _load_skill_requirements


def source_skills(roots: list[Path]) -> list[Path]:
    return [skill for root in roots if root.is_dir() for skill in sorted(root.iterdir()) if skill.is_dir()]


def installed(repo: Path, harnesses: tuple[str, ...]) -> list[tuple[str, Path, dict]]:
    return [
        (h, skill, _load_skill_requirements(str(skill / "requires.toml")))
        for h in harnesses
        for skill in source_skills([repo / h / "skills"])
        if (skill / "requires.toml").is_file()
    ]


def check_install(repo: Path, skills: list[Path], harnesses: tuple[str, ...]) -> None:
    missing = []
    tables = [(h, skill, _load_skill_requirements(str(skill / "requires.toml"))) for h in harnesses for skill in skills]
    for harness, skill, table in tables:
        for entry in table.get("skill", []):
            target = repo / harness / "skills" / entry["name"] / "SKILL.md"
            if not target.is_file():
                command = entry["install"].replace("<harness>", str(repo / harness))
                missing.append(f"{skill.name}: missing {target}; from its source checkout run {command}")
    if missing:
        raise ValueError("PLUGIN_UNAVAILABLE: " + "; ".join(missing))
    for finding in required_files(repo, tables, source=True):
        print(f"{finding['skill']}: Missing {finding['path']}: {finding['why']}; {finding['remedy']}")


def required_files(
    repo: Path, tables: list[tuple[str, Path, dict]], *, source: bool = False, owners: dict | None = None
) -> list[dict]:
    findings = []
    seen = set()
    if owners is None:
        record = repo / ".atm-bd/installed.toml"
        owners = tomllib.loads(record.read_text()).get("atm-bd", {}).get("plugins", {}) if record.is_file() else {}
    owners = owners or {}
    for harness, skill, table in tables:
        for entry in table.get("file", []):
            path = entry["path"].replace("<harness>", harness)
            target = (repo / path).resolve()
            if not target.is_relative_to(repo.resolve()):
                raise ValueError(f"REQUIREMENTS_INVALID: {skill / 'requires.toml'}: {path}; use a repository path")
            key = (skill.name, path)
            if key in seen or target.is_file():
                continue
            seen.add(key)
            reference = entry.get("reference")
            if reference:
                owner = next(
                    (
                        name
                        for name, item in owners.items()
                        if f"skills/{skill.name}/requires.toml" in item.get("files", [])
                    ),
                    skill.name,
                )
                reference = (
                    (skill / reference)
                    if source or (skill / reference).is_file()
                    else (repo / ".atm-bd" / owner / reference)
                )
            remedy = f"add {path}"
            if reference:
                remedy += f"; copy {reference} as a starting point"
            diagnostic = f"REQUIREMENT_FILE_MISSING: {skill.name}: {path}: {entry['why']}; {remedy}"
            findings.append(
                {"skill": skill.name, "path": path, "why": entry["why"], "remedy": remedy, "diagnostic": diagnostic}
            )
    return findings


def runtime(tables: list[tuple[str, Path, dict]], skill: str, path: str) -> bool:
    return any(
        table_skill.name == skill and fnmatch.fnmatchcase(path, item["path"].replace("<harness>", harness))
        for harness, table_skill, table in tables
        for item in table.get("runtime", [])
    )
