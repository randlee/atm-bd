from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TypeAlias, TypedDict, TypeGuard

PHASE = re.compile(r"[a-z0-9]+")
SPRINT_NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
GROUP_REF = "group"
PHASE_DIR = Path(".atm-bd")
PLAN_KEYS = frozenset({"sprint", "depends_on"})
JsonValue: TypeAlias = None | bool | int | float | str | list["JsonValue"] | dict[str, "JsonValue"]
JsonObject: TypeAlias = dict[str, JsonValue]


class PhaseConfig(TypedDict):
    plan: str
    root: str
    integration_branch: str
    lead: str


class PlanRow(TypedDict):
    sprint: str
    depends_on: list[str]


def is_object_list(value: object) -> TypeGuard[list[object]]:
    return isinstance(value, list)


def is_object_mapping(value: object) -> TypeGuard[dict[object, object]]:
    return isinstance(value, dict)


def is_json_value(value: object) -> TypeGuard[JsonValue]:
    if value is None or isinstance(value, (bool, int, float, str)):
        return True
    if is_object_list(value):
        return all(is_json_value(item) for item in value)
    if is_object_mapping(value):
        for key, item in value.items():
            if not isinstance(key, str) or not is_json_value(item):
                return False
        return True
    return False


def is_json_object(value: object) -> TypeGuard[JsonObject]:
    if not is_object_mapping(value):
        return False
    for key, item in value.items():
        if not isinstance(key, str) or not is_json_value(item):
            return False
    return True


def string_list(value: object) -> TypeGuard[list[str]]:
    return is_object_list(value) and all(isinstance(item, str) for item in value)


def phase_of_root(root: str) -> str:
    match = re.fullmatch(r".+-phase-([a-z0-9]+)", root)
    if not match:
        raise RuntimeError(f"root bead id {root!r} is not <prefix>-phase-<phase>")
    return match.group(1)


def sprint_bead_id(prefix: str, sprint: str) -> str:
    return f"{prefix}-{sprint}"


def group_id(container: str, step: str) -> str:
    """A poured sprint-group bead: `<container>.group-<step>` (bead_formulas.attach_id)."""
    return f"{container}.{GROUP_REF}-{step}"


def parse_plan(text: str, where: str = "plan") -> tuple[list[PlanRow], list[str]]:
    """The plan file's rows and every schema problem in it ("<where>:<line>: <problem>")."""
    rows: list[PlanRow] = []
    problems: list[str] = []
    seen: set[str] = set()
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        at = f"{where}:{number}"
        try:
            value: object = json.loads(line)
        except json.JSONDecodeError as exc:
            problems.append(f"{at}: not JSON: {exc}")
            continue
        if not is_json_object(value) or "sprint" not in value or set(value) - PLAN_KEYS:
            problems.append(at + ': each line is {"sprint": "<name>"} with an optional "depends_on" list, nothing else')
            continue
        sprint = value.get("sprint")
        if not isinstance(sprint, str) or not SPRINT_NAME.fullmatch(sprint):
            problems.append(f"{at}: sprint {sprint!r} is not a lowercase a-z0-9- name")
            continue
        depends_value = value.get("depends_on", [])
        if not string_list(depends_value) or not all(dep for dep in depends_value):
            problems.append(f"{at}: {sprint}: depends_on must be a list of sprint names")
            continue
        depends_on = depends_value
        if sprint in seen:
            problems.append(f"{at}: sprint {sprint} is listed twice")
            continue
        if sprint in depends_on or len(set(depends_on)) != len(depends_on):
            problems.append(f"{at}: {sprint}: depends_on has a duplicate or names the sprint itself")
            depends_on = [d for d in dict.fromkeys(depends_on) if d != sprint]
        seen.add(sprint)
        rows.append({"sprint": sprint, "depends_on": depends_on})
    if not rows and not problems:
        problems.append(f"{where}: the plan lists no sprints")
    for row in rows:
        unknown = [d for d in row["depends_on"] if d not in seen]
        if unknown:
            problems.append(f"{where}: {row['sprint']} depends_on unknown sprint(s): {', '.join(unknown)}")
            row["depends_on"] = [d for d in row["depends_on"] if d in seen]
    return rows, problems


def bead_prefix(root: str | None, start: Path) -> str:
    if root:
        match = re.fullmatch(r"(.+)-phase-[a-z0-9]+", root)
        if match:
            return match.group(1)
        raise RuntimeError(f"root bead id {root!r} is not <prefix>-phase-<phase>")
    from .bd import Bd

    return Bd(start).prefix()


def load_phase_config(repo: Path, phase_name: str) -> PhaseConfig:
    from atm_bd_types import Refusal

    from .phase import _raw

    path = repo / ".atm-bd" / f"phase-{phase_name}.toml"
    raw = _raw(path)
    if isinstance(raw, Refusal):
        raise RuntimeError(raw.message())  # noqa: TRY004
    for key in ("plan", "root", "integration_branch", "lead"):
        if not isinstance(raw.get(key), str) or not raw[key]:
            raise RuntimeError(f"{path}: {key} must be a nonempty string")
    return {
        "plan": raw["plan"],
        "root": raw["root"],
        "integration_branch": raw["integration_branch"],
        "lead": raw["lead"],
    }
