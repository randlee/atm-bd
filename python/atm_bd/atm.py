"""ATM CLI operations for phase hook and cron registrations."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

from atm_bd_types import ErrorId, Refusal

from . import COMMAND_TIMEOUT_SECONDS, START_STOP_COMMAND_TIMEOUT_SECONDS
from .command import MISSING_PROGRAM_CODE, CommandFailed, Ok, run_result


def _run(args, team: str | None, phase: str, cwd: Path, *, identity=None, runner=None, timeout=None):
    env = {**os.environ, **({} if team is None else {"ATM_TEAM": team})}
    env |= {} if identity is None else {"ATM_IDENTITY": identity}
    timeout = START_STOP_COMMAND_TIMEOUT_SECONDS if timeout is None else timeout
    # Owner 12-20 ("option" changes): ATM calls run on command.run_result. A failed exit stays a completed process
    # for _command_failure; a missing program or a timeout stays an ATM_UNAVAILABLE refusal, as before.
    done = (runner or run_result)(args, "", cwd=cwd, timeout_s=timeout, env=env)
    if isinstance(done, Ok):
        return subprocess.CompletedProcess(args, done.value.code, done.value.stdout, "")
    error = done.error
    if isinstance(error, CommandFailed) and error.code != MISSING_PROGRAM_CODE:
        return subprocess.CompletedProcess(args, error.code, "", error.stderr)
    reason = getattr(error, "stderr", "") or f"Command '{args}' timed out after {timeout} seconds"
    return Refusal(ErrorId.ATM_UNAVAILABLE, phase=phase, reason=reason)


def _command_failure(args: list[str], result: subprocess.CompletedProcess[str]) -> Refusal:
    message = (result.stderr or result.stdout).strip() or f"command exited {result.returncode}"
    return Refusal(ErrorId.ATM_UNAVAILABLE, reason=f"{' '.join(args[:3])}: {message}")


def _rows(
    kind: str, phase: str, team: str, cwd: Path, *, identity: str | None = None
) -> list[dict[str, Any]] | Refusal:
    args = ["atm", kind, "list", "--phase", phase, "--json"]
    result = _run(args, team, phase, cwd, identity=identity) if identity is not None else _run(args, team, phase, cwd)
    return _objects(result, args, f"atm {kind} list", "a JSON array")


def _objects(result, args: list[str], label: str, noun: str, key: str | None = None):
    if isinstance(result, Refusal):
        return result
    if result.returncode:
        return _command_failure(args, result)
    try:
        value = json.loads(result.stdout)
        value = value[key] if key else value
        if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
            raise TypeError(f"{label} did not return {noun}")
        return value
    except (KeyError, json.JSONDecodeError, TypeError) as error:
        return Refusal(ErrorId.ATM_UNAVAILABLE, reason=f"{label}: {error}")


def _members(team: str | None, phase: str, cwd: Path, runner, identity: str | None):
    """The team's roster rows from one bounded `atm members --json`."""
    args = ["atm", "members", *(("--team", team) if team else ()), "--json"]
    # Workaround for https://github.com/randlee/atm-core/issues/2712: team roster reads take 2.77s.
    result = _run(
        args, team or None, phase, cwd, identity=identity or None, runner=runner, timeout=COMMAND_TIMEOUT_SECONDS
    )
    return _objects(result, args, "atm members", "an array of member objects", "members")


def read_team_roles(
    team: str | None, phase: str, cwd: Path, runner=None, *, identity: str | None = None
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


def validate_phase_lead(config: Any, cwd: Path) -> Refusal | None:
    """Return a typed roster-miss diagnostic without requiring a roster role."""
    roster = read_team_roles(config.team, config.phase, cwd)
    if isinstance(roster, Refusal):
        return roster
    if config.phase_lead not in roster:
        return Refusal(ErrorId.PHASE_LEAD_NOT_ON_TEAM, agent=config.phase_lead, team=config.team, phase=config.phase)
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
    return [
        ["atm", "hook", "disable", "--phase", phase],
        ["atm", "cron", "end", "--phase", phase],
        ["atm", "cron", "end", "--phase", f"{phase}-queues"],
    ]


def _settled(command: list[str], team: str, phase: str, cwd: Path) -> bool | Refusal:
    """Whether a failed command already holds: its registration is active, or none is left to end."""
    kind, verb = command[1], command[2]
    rows = _rows(kind, (phase := _flag(command, "--phase") or phase), team, cwd)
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
            if settled is not True:
                return settled or (result if isinstance(result, Refusal) else _command_failure(command, result))
    return None


def disable_phase(team: str, phase: str, cwd: Path) -> Refusal | None:
    return run_commands(stop_commands(phase), team, phase, cwd)
