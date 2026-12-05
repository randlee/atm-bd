"""Resolve active-phase role directives for an ATM identity."""

from __future__ import annotations

import os
import re
import shlex
import tomllib
from pathlib import Path
from typing import Any

from atm_bd_types import ErrorId, Refusal

from . import atm, phase


class InstructionsFailure(ValueError):
    """A typed, actionable refusal from the instructions command."""

    def __init__(self, field: str, remedy: str) -> None:
        self.refusal = Refusal(ErrorId.REQUEST_INVALID, field=field)
        super().__init__(f"{self.refusal.message()} {remedy}")


def _read_installed(repo: Path) -> dict[str, Any]:
    path = repo / ".atm-bd" / "installed.toml"
    try:
        with path.open("rb") as stream:
            document = tomllib.load(stream)
        value = document["atm-bd"]["plugins"]
        if not isinstance(value, dict):
            raise TypeError("plugins must be a table")
        return value
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise InstructionsFailure(
            "installed plugins", f"Run `atm-bd install atm-bd-lite --repo {shlex.quote(str(repo))}` and retry."
        ) from error


def _active_phases(repo: Path, identity: str) -> list[Any]:
    phases = []
    for path in sorted((repo / ".atm-bd").glob("phase-*.toml")):
        name = path.name[len("phase-") : -len(".toml")]
        config = phase.load(repo, name)
        if isinstance(config, Refusal):
            raise InstructionsFailure("phase configuration", f"Fix {path} and retry.")
        agent = identity.split("@", 1)[0]
        roster = atm.read_team_roles(config.team, config.phase, repo, identity=identity)
        if isinstance(roster, Refusal):
            raise InstructionsFailure(
                "roster", f"Run `atm members --team {shlex.quote(config.team)} --json` and retry."
            )
        if agent not in roster or ("@" in identity and identity != f"{agent}@{config.team}"):
            raise InstructionsFailure(
                "caller",
                f"{identity} is not a member of team {config.team}. "
                f"Choose a member from `atm members --team {shlex.quote(config.team)} --json` "
                "and retry with `--identity` set to that member.",
            )
        active = False
        for kind in ("hook", "cron"):
            rows = atm._rows(kind, config.phase, config.team, repo, identity=identity)
            if isinstance(rows, Refusal):
                raise InstructionsFailure("active phases", f"Check ATM registrations for {config.phase} and retry.")
            active |= any(
                row.get("team") == config.team and row.get("phase") == config.phase and row.get("active") is True
                for row in rows
            )
        if active:
            phases.append(config)
    return phases


def _plugin_for(config: Any, installed: dict[str, Any]) -> str | None:
    package = config.plugin.profile.package
    for name in (package, package.replace("_", "-")):
        if name in installed:
            return name
    return None


def _check_file(repo: Path, relative: str, plugin: str) -> None:
    path = repo / relative
    if not path.is_file() or not path.resolve().is_relative_to(repo.resolve()):
        raise InstructionsFailure(
            "role file",
            f"Restore {relative} by running `atm-bd install {shlex.quote(plugin)} --repo {shlex.quote(str(repo))}` and retry.",
        )


def resolve(repo: Path, identity: str | None = None) -> list[str]:
    """Return pointers only; phase and roster data are read without mutations."""
    repo = repo.resolve()
    identity = identity or os.environ.get("ATM_IDENTITY", "")
    if not identity:
        raise InstructionsFailure("identity", "Set ATM_IDENTITY or pass `--identity`, then retry.")
    phases = _active_phases(repo, identity)
    agent = identity.split("@", 1)[0]
    if any(
        agent == config.phase_lead and ("@" not in identity or identity == f"{agent}@{config.team}")
        for config in phases
    ):
        role = "phase-lead"
    else:
        team = identity.split("@", 1)[1] if "@" in identity else None
        roles = atm.read_team_roles(team, "", repo, identity=identity)
        if isinstance(roles, Refusal):
            raise InstructionsFailure("roster", "Check `atm members --json` and retry.")
        role = roles.get(agent, "")
    if role not in {"phase-lead", "dev", "architect", "qa", "publisher"}:
        raise InstructionsFailure("role", f"Assign {identity} a known agent_type in the ATM roster and retry.")
    installed = _read_installed(repo)
    lines = []
    for config in phases:
        name = _plugin_for(config, installed)
        if name is None:
            continue
        entry = installed.get(name, {})
        roles = entry.get("roles", {}) if isinstance(entry, dict) else {}
        if name and isinstance(roles, dict) and role in roles:
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name):
                raise InstructionsFailure("plugin", "Reinstall the plugin with a valid name and retry.")
            relative = f".{name}/{role}/{role}-role.md"
            _check_file(repo, relative, name)
            lines.append(f"{name} phase-{config.phase} in progress. Read {relative} for your directive")
    if not lines:
        relative = f".atm-bd/base/{role}-role.md"
        _check_file(repo, relative, next(iter(sorted(installed)), "atm-bd-lite"))
        lines.append(f"Read {relative} for your directive")
    return lines
