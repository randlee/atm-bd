"""ATM CLI operations for phase hook and cron registrations."""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from importlib.machinery import PathFinder
from pathlib import Path
from typing import Any

from atm_bd_types import ErrorId, Finding, Refusal

from . import COMMAND_TIMEOUT_SECONDS, START_STOP_COMMAND_TIMEOUT_SECONDS
from .command import CommandRunner
from .command import run as run_command


def _run(
    args: list[str], team: str, phase: str, cwd: Path, *, identity: str | None = None
) -> subprocess.CompletedProcess[str] | Refusal:
    env = os.environ.copy()
    env["ATM_TEAM"] = team
    if identity is not None:
        env["ATM_IDENTITY"] = identity
    return run_command(
        args,
        cwd=cwd,
        phase=phase,
        error_id=ErrorId.ATM_UNAVAILABLE,
        timeout=START_STOP_COMMAND_TIMEOUT_SECONDS,
        env=env,
    )


def _command_failure(args: list[str], result: subprocess.CompletedProcess[str]) -> Refusal:
    message = (result.stderr or result.stdout).strip() or f"command exited {result.returncode}"
    return Refusal(ErrorId.ATM_UNAVAILABLE, reason=f"{' '.join(args[:3])}: {message}")


def _rows(
    kind: str, phase: str, team: str, cwd: Path, *, identity: str | None = None
) -> list[dict[str, Any]] | Refusal:
    args = ["atm", kind, "list", "--phase", phase, "--json"]
    result = _run(args, team, phase, cwd, identity=identity) if identity is not None else _run(args, team, phase, cwd)
    if isinstance(result, Refusal):
        return result
    if result.returncode:
        return _command_failure(args, result)
    try:
        value = json.loads(result.stdout)
        if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
            raise TypeError(f"atm {kind} list did not return a JSON array")
        return value
    except (json.JSONDecodeError, TypeError) as error:
        return Refusal(ErrorId.ATM_UNAVAILABLE, reason=f"atm {kind} list: {error}")


def read_team_roles(
    team: str | None,
    phase: str,
    cwd: Path,
    runner: CommandRunner | None = None,
    *,
    identity: str | None = None,
) -> dict[str, str] | Refusal:
    """Read name and alias to agent-type mappings with one bounded ATM call."""
    args = ["atm", "members"]
    if team:
        args.extend(("--team", team))
    args.append("--json")
    result = run_command(
        args,
        cwd=cwd,
        phase=phase,
        error_id=ErrorId.ATM_UNAVAILABLE,
        timeout=COMMAND_TIMEOUT_SECONDS,
        runner=runner,
        env={**os.environ, **({"ATM_TEAM": team} if team else {}), **({"ATM_IDENTITY": identity} if identity else {})},
    )
    if isinstance(result, Refusal):
        return result
    if result.returncode:
        return _command_failure(args, result)
    try:
        value = json.loads(result.stdout)
        members = value["members"]
        if not isinstance(members, list):
            raise TypeError("atm members did not return a members array")
        roles: dict[str, str] = {}
        for member in members:
            if not isinstance(member, dict):
                raise TypeError("atm members returned a non-object member")
            role = member.get("agent_type")
            if not isinstance(role, str) or not role:
                raise TypeError("atm members returned a member without agent_type")
            for key in ("name", "alias"):
                name = member.get(key)
                if name is not None:
                    if not isinstance(name, str) or not name:
                        raise TypeError(f"atm members returned an invalid {key}")
                    roles[name] = role
        return roles
    except (KeyError, json.JSONDecodeError, TypeError) as error:
        return Refusal(ErrorId.ATM_UNAVAILABLE, reason=f"atm members: {error}")


def validate_phase_lead(config: Any, cwd: Path, roster: dict[str, str] | None = None) -> Refusal | None:
    """Return a typed roster-miss diagnostic without requiring a roster role."""
    roster_result = read_team_roles(config.team, config.phase, cwd) if roster is None else roster
    if isinstance(roster_result, Refusal):
        return roster_result
    if config.phase_lead not in roster_result:
        return Refusal(
            ErrorId.PHASE_LEAD_NOT_ON_TEAM,
            agent=config.phase_lead,
            team=config.team,
            phase=config.phase,
        )
    return None


def validate_roster(
    team: str,
    roster: dict[str, str],
    roles: dict[str, str],
    planned_holders: dict[str, str | None],
) -> list[Finding]:
    """Return nonblocking warnings for absent roles and mismatched planned holders."""
    findings = [
        Finding(
            f"ROSTER_ROLE_MISSING: team {team} has no member with agent_type {role}, "
            f"required for profile role {prompt}. Add a team member with agent_type {role}.",
            False,
        )
        for role, prompt in sorted(roles.items())
        if role.replace("_", "-").lower() != "phase-lead"
        if role not in roster.values()
    ]
    for planned_role, holder in sorted(planned_holders.items()):
        if not holder:
            continue
        actual = roster.get(holder)
        if actual is None and planned_role != "lead":
            findings.append(
                Finding(
                    f"ROSTER_ROLE_HOLDER_MISSING: planned {planned_role} {holder} is not a member "
                    f"of team {team}. Add {holder} to the team or update the planned {planned_role}.",
                    False,
                )
            )
        elif actual is not None and actual != planned_role:
            findings.append(
                Finding(
                    f"ROSTER_ROLE_MISMATCH: planned {planned_role} {holder} has agent_type {actual}. "
                    f"Set {holder}'s agent_type to {planned_role} or update the planned {planned_role}.",
                    False,
                )
            )
    return findings


def _already_registered(kind: str, team: str, phase: str, cwd: Path, expected: dict[str, Any]) -> bool | Refusal:
    rows = _rows(kind, phase, team, cwd)
    if isinstance(rows, Refusal):
        return rows
    return any(
        row.get("team") == team
        and row.get("phase") == phase
        and row.get("active") is True
        and all(row.get(key) == value for key, value in expected.items())
        for row in rows
    )


def register_hook(
    team: str, phase: str, hook: str, module: str, cwd: Path, *, profile_package: str | None = None
) -> Refusal | None:
    module_path = _module_path(module, cwd, profile_package)
    args = [
        "atm",
        "hook",
        "register",
        hook,
        "--module",
        str(module_path),
        "--phase",
        phase,
        "--cwd",
        str(cwd),
        "--json",
    ]
    result = _run(args, team, phase, cwd)
    if isinstance(result, Refusal):
        return result
    if result.returncode == 0:
        return None
    matches = _already_registered(
        "hook",
        team,
        phase,
        cwd,
        {"hook": hook, "module_path": str(module_path), "cwd": str(cwd.resolve())},
    )
    if matches is True:
        return None
    return matches if isinstance(matches, Refusal) else _command_failure(args, result)


def start_cron(
    team: str,
    phase: str,
    name: str,
    expression: str,
    module: str,
    stop: str,
    cwd: Path,
    *,
    profile_package: str | None = None,
) -> Refusal | None:
    module_path = _module_path(module, cwd, profile_package)
    custom = json.dumps({"stop": stop}, separators=(",", ":"))
    args = [
        "atm",
        "cron",
        "start",
        name,
        "--cron",
        expression,
        "--module",
        str(module_path),
        "--phase",
        phase,
        "--until-hook",
        "--cwd",
        str(cwd),
        "--custom",
        custom,
    ]
    result = _run(args, team, phase, cwd)
    if isinstance(result, Refusal):
        return result
    if result.returncode == 0:
        return None
    matches = _already_registered(
        "cron",
        team,
        phase,
        cwd,
        {
            "name": name,
            "module_path": str(module_path),
            "cwd": str(cwd.resolve()),
            "cron_expr": expression,
            "custom": {"stop": stop},
        },
    )
    if matches is True:
        return None
    return matches if isinstance(matches, Refusal) else _command_failure(args, result)


def register_phase(config: Any, cwd: Path) -> Refusal | None:
    refusal = validate_phase(config, cwd)
    if refusal is not None:
        return refusal
    profile_package = config.plugin.profile.package
    for hook in config.hooks:
        refusal = register_hook(
            config.team, config.phase, hook.name.as_str(), hook.module, cwd, profile_package=profile_package
        )
        if refusal is not None:
            return refusal
    for cron in config.cron:
        refusal = start_cron(
            config.team,
            config.phase,
            cron.name,
            cron.expression,
            cron.module,
            cron.stop,
            cwd,
            profile_package=profile_package,
        )
        if refusal is not None:
            return refusal
    return None


def validate_phase(config: Any, cwd: Path | None = None) -> Refusal | None:
    """Resolve entry points and compare config hook timeouts before plugin start."""
    try:
        profile_package = config.plugin.profile.package
        for hook in config.hooks:
            path = _module_path(hook.module, cwd, profile_package)
            declared = _declared_timeout(path, "TIMEOUT_MS")
            if declared != hook.timeout_ms:
                raise ValueError(f"hook {hook.name.as_str()} timeout_ms does not match {path} TIMEOUT_MS")
        for cron in config.cron:
            _module_path(cron.module, cwd, profile_package)
    except (ImportError, OSError, SyntaxError, TypeError, ValueError) as error:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause=str(error))
    return None


def _module_path(module: str, cwd: Path | None = None, profile_package: str | None = None) -> Path:
    """Resolve selected profile scripts first, then normal importable modules."""
    if cwd is not None and profile_package:
        parts = module.split(".")
        if any(not part or part in {".", ".."} or "/" in part or "\\" in part for part in parts):
            raise ImportError(f"configured module {module!r} is not a safe module path")
        skill_name = profile_package.rsplit(".", 1)[-1].replace("_", "-")
        scripts = cwd / ".claude" / "skills" / skill_name / "scripts"
        if scripts.is_dir():
            relative = Path(*parts)
            matches = [
                candidate
                for candidate in (scripts / relative.with_suffix(".py"), scripts / relative / "__init__.py")
                if candidate.is_file()
            ]
            if len(matches) > 1:
                raise ImportError(f"configured module {module!r} is ambiguous in {scripts}")
            if matches:
                return matches[0].resolve()
    search_path = sys.path
    if cwd is not None:
        working_directory = cwd.resolve()
        search_path = [entry for entry in sys.path if entry and Path(entry).resolve() != working_directory]
    spec = _find_import_spec(module, search_path)
    if spec is not None and spec.origin is not None:
        return Path(spec.origin).resolve()
    raise ModuleNotFoundError(f"configured module {module!r} could not be resolved")


def _find_import_spec(module: str, search_path: list[str]) -> Any:
    """Find a top-level or dotted module using an explicit, filtered search path."""
    fullname = ""
    locations = search_path
    spec = None
    for part in module.split("."):
        fullname = f"{fullname}.{part}" if fullname else part
        try:
            spec = PathFinder.find_spec(fullname, locations)
        except (ImportError, ModuleNotFoundError, ValueError):
            return None
        if spec is None or fullname != module:
            if spec is None or spec.submodule_search_locations is None:
                return None
            locations = list(spec.submodule_search_locations)
    return spec


def _declared_timeout(path: Path, name: str) -> int:
    try:
        source = path.read_text(encoding="utf-8")
    except OSError as error:
        raise ValueError(f"cannot read configured module {path}: {error}") from error
    # ATM parses module-level literal timeout declarations; this comparison catches
    # config/module mismatches that the registration command has no flag to express.
    try:
        tree = ast.parse(source, filename=str(path))
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == name for target in node.targets
            ):
                value = ast.literal_eval(node.value)
                if type(value) is int and value > 0:
                    return value
    except (SyntaxError, TypeError, ValueError) as error:
        raise ValueError(f"cannot read timeout from configured module {path}: {error}") from error
    raise ValueError(f"configured module {path} must declare positive {name}")


def disable_phase(team: str, phase: str, cwd: Path) -> Refusal | None:
    for kind, args in (
        ("hook", ["atm", "hook", "disable", "--phase", phase]),
        ("cron", ["atm", "cron", "end", "--phase", phase]),
    ):
        result = _run(args, team, phase, cwd)
        if isinstance(result, Refusal) or result.returncode:
            rows = _rows(kind, phase, team, cwd)
            if isinstance(rows, Refusal):
                return rows
            if any(row.get("team") == team and row.get("phase") == phase and row.get("active") is True for row in rows):
                if isinstance(result, Refusal):
                    return result
                return _command_failure(args, result)
    return None
