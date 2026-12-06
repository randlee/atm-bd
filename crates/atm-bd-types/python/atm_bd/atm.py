"""ATM CLI operations for phase hook and cron registrations."""

from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from atm_bd_types import ErrorId, Refusal

from . import COMMAND_TIMEOUT_SECONDS, START_STOP_COMMAND_TIMEOUT_SECONDS
from .command import CommandRunner
from .command import run as run_command


def template_source(path: Path, vars: Mapping[str, object]) -> dict[str, object]:
    """ATM's `Template` message_source for one template file and its variables (what `--template --vars` sends)."""
    path = path.resolve(strict=True)
    return {
        "canonical_template_path": str(path), "canonical_template_root": str(path.parent),
        "raw_file_bytes": list(path.read_bytes()), "input_defaults": {},
        "var_file_values": dict(vars), "explicit_values": {}, "environment_values": {},
    }  # fmt: skip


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


def _members(team: str | None, phase: str, cwd: Path, runner: CommandRunner | None, identity: str | None):
    """The team's roster rows from one bounded `atm members --json`."""
    args = ["atm", "members", *(("--team", team) if team else ()), "--json"]
    env = {**os.environ, **({"ATM_TEAM": team} if team else {}), **({"ATM_IDENTITY": identity} if identity else {})}
    result = run_command(
        args, cwd=cwd, phase=phase, error_id=ErrorId.ATM_UNAVAILABLE, timeout=COMMAND_TIMEOUT_SECONDS,
        runner=runner, env=env,
    )  # fmt: skip
    if isinstance(result, Refusal):
        return result
    if result.returncode:
        return _command_failure(args, result)
    try:
        members = json.loads(result.stdout)["members"]
        if not isinstance(members, list) or any(not isinstance(member, dict) for member in members):
            raise TypeError("atm members did not return an array of member objects")
        return members
    except (KeyError, json.JSONDecodeError, TypeError) as error:
        return Refusal(ErrorId.ATM_UNAVAILABLE, reason=f"atm members: {error}")


def read_team_roles(
    team: str | None,
    phase: str,
    cwd: Path,
    runner: CommandRunner | None = None,
    *,
    identity: str | None = None,
) -> dict[str, str] | Refusal:
    """Read name and alias to agent-type mappings with one bounded ATM call."""
    members = _members(team, phase, cwd, runner, identity)
    if isinstance(members, Refusal):
        return members
    roles: dict[str, str] = {}
    for member in members:
        role = member.get("agent_type")
        names = [member[key] for key in ("name", "alias") if member.get(key) is not None]
        if not isinstance(role, str) or not role or any(not isinstance(name, str) or not name for name in names):
            return Refusal(ErrorId.ATM_UNAVAILABLE, reason="atm members: a member has no agent_type or a bad name")
        roles.update(dict.fromkeys(names, role))
    return roles


def read_task_limits(team: str | None, phase: str, cwd: Path, runner: CommandRunner | None = None) -> dict[str, int]:
    """Each member's roster task limit (`atm teams update-member --max-tasks`); none when the roster is unread."""
    members = _members(team, phase, cwd, runner, None)
    limits: dict[str, int] = {}
    for member in [] if isinstance(members, Refusal) else members:
        limit = (member.get("extra") or {}).get("max_tasks")
        if isinstance(limit, int) and limit > 0:
            limits.update({member[key]: limit for key in ("name", "alias") if isinstance(member.get(key), str)})
    return limits


def validate_phase_lead(config: Any, cwd: Path) -> Refusal | None:
    """Return a typed roster-miss diagnostic without requiring a roster role."""
    roster = read_team_roles(config.team, config.phase, cwd)
    if isinstance(roster, Refusal):
        return roster
    if config.phase_lead not in roster:
        return Refusal(
            ErrorId.PHASE_LEAD_NOT_ON_TEAM,
            agent=config.phase_lead,
            team=config.team,
            phase=config.phase,
        )
    return None


def _flag(command: list[str], name: str) -> str | None:
    return command[command.index(name) + 1] if name in command[:-1] else None


def hook_command(hook: str, module: Path, phase: str, cwd: Path) -> list[str]:
    """Register one task hook script for the phase."""
    return ["atm", "hook", "register", hook, "--module", str(module), "--phase", phase, "--cwd", str(cwd), "--json"]


def cron_command(name: str, expression: str, module: Path, phase: str, cwd: Path) -> list[str]:
    """Start one cron script for the phase; it runs until `atm-bd stop` ends it."""
    return ["atm", "cron", "start", name, "--cron", expression, "--module", str(module), "--phase", phase,
            "--until-hook", "--cwd", str(cwd)]  # fmt: skip


def stop_commands(phase: str) -> list[list[str]]:
    return [["atm", "hook", "disable", "--phase", phase], ["atm", "cron", "end", "--phase", phase]]


def _settled(command: list[str], team: str, phase: str, cwd: Path) -> bool | Refusal:
    """Whether a failed command already holds: its registration is active, or none is left to end."""
    kind, verb = command[1], command[2]
    rows = _rows(kind, phase, team, cwd)
    if isinstance(rows, Refusal):
        return rows
    active = [
        row for row in rows if row.get("team") == team and row.get("phase") == phase and row.get("active") is True
    ]
    if verb in ("disable", "end"):
        return not active
    expected: dict[str, Any] = {"module_path": _flag(command, "--module"), "cwd": str(cwd.resolve())}
    expected.update(
        {"hook": command[3]} if kind == "hook" else {"name": command[3], "cron_expr": _flag(command, "--cron")}
    )
    return any(all(row.get(key) == value for key, value in expected.items()) for row in active)


def run_commands(commands: list[list[str]], team: str, phase: str, cwd: Path) -> Refusal | None:
    """Run a profile method's atm commands in order; the first one that fails and does not already hold stops it."""
    for command in commands:
        result = _run(command, team, phase, cwd)
        if isinstance(result, Refusal) or result.returncode:
            settled = _settled(command, team, phase, cwd) if command[1:2] in (["hook"], ["cron"]) else False
            if settled is True:
                continue
            if isinstance(settled, Refusal):
                return settled
            return result if isinstance(result, Refusal) else _command_failure(command, result)
    return None


def disable_phase(team: str, phase: str, cwd: Path) -> Refusal | None:
    return run_commands(stop_commands(phase), team, phase, cwd)
