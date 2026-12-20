"""Resolve the startup lines for an ATM identity: session, role directive and active-phase role files."""

from __future__ import annotations

import os
import re
import shlex
import sys
from pathlib import Path
from typing import Any

from atm_bd_types import ErrorId, Refusal

from . import atm, phase, plugins
from .profile import context


class InstructionsFailure(ValueError):
    """A typed, actionable refusal from the instructions command."""

    def __init__(self, field: str, remedy: str) -> None:
        self.refusal = Refusal(ErrorId.REQUEST_INVALID, field=field)
        super().__init__(f"{self.refusal.message()} {remedy}")


def _identity_team(identity: str) -> str | None:
    return identity.split("@", 1)[1] if "@" in identity else os.environ.get("ATM_TEAM") or None


def _members_command(team: str | None) -> str:
    return shlex.join(["atm", "members", *(["--team", team] if team else []), "--json"])


def _active_phases(repo: Path, identity: str) -> list[Any]:
    phases = []
    for path in sorted((repo / ".atm-bd").glob("phase-*.toml")):
        name = path.name[len("phase-") : -len(".toml")]
        phase_identity = phase.load_identity_for_stop(repo, name)
        if isinstance(phase_identity, Refusal):
            raise InstructionsFailure("phase configuration", f"Fix {path} and retry.")
        caller_team = _identity_team(identity)
        if caller_team is not None and phase_identity[1] != caller_team:
            continue
        name, team = phase_identity
        agent = identity.split("@", 1)[0]
        roster = atm.read_team_roles(team, name, repo, identity=identity)
        if isinstance(roster, Refusal):
            raise InstructionsFailure("roster", f"Run `atm members --team {shlex.quote(team)} --json` and retry.")
        if agent not in roster or ("@" in identity and identity != f"{agent}@{team}"):
            raise InstructionsFailure(
                "caller",
                f"{identity} is not a member of team {team}. "
                f"Choose a member from `atm members --team {shlex.quote(team)} --json` "
                "and retry with `--identity` set to that member.",
            )
        active = False
        for kind in ("hook", "cron"):
            rows = atm._rows(kind, name, team, repo, identity=identity)
            if isinstance(rows, Refusal):
                raise InstructionsFailure("active phases", f"Check ATM registrations for {name} and retry.")
            active |= any(
                row.get("team") == team and row.get("phase") == name and row.get("active") is True for row in rows
            )
        if not active:
            continue  # a past phase's file is never loaded, whatever its format
        config = phase.load(repo, name)
        if isinstance(config, Refusal):
            raise InstructionsFailure("phase configuration", f"{config.message()} Fix {path} and retry.")
        phases.append(config)
    return phases


AGENT_FILES = {"qa": "quality-mgr"}  # a role whose agent file is not named after the role


def resolve(repo: Path, harness: str, identity: str | None = None, session: str | None = None) -> list[str]:
    """Return the session line (when `session` is given), the role's directive line and each active phase's
    role-file lines; phase and roster data are read without mutations."""
    # ADR-ABD-0001: the caller supplies the primary checkout
    identity = identity or os.environ.get("ATM_IDENTITY", "")
    if not identity:
        raise InstructionsFailure("identity", "Set ATM_IDENTITY or pass `--identity`, then retry.")
    team = _identity_team(identity)
    lines = [] if session is None else [f"session={session} team={team or ''} identity={identity}"]
    roles = atm.read_team_roles(team, "", repo, identity=identity)
    if isinstance(roles, Refusal):
        raise InstructionsFailure("roster", f"Check `{_members_command(team)}` and retry.")
    agent = identity.split("@", 1)[0]
    if agent not in roles:
        remedy = f"Choose a member from `{_members_command(team)}` and retry with `--identity` set to that member."
        print(InstructionsFailure("identity", f"{identity} is not in the ATM roster. {remedy}"), file=sys.stderr)
        return lines
    role = roles[agent]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", role):
        return lines
    lines.append(f"Read .{harness}/agents/{AGENT_FILES.get(role, role)}.md for your directive")
    for config in _active_phases(repo, identity):
        lead = agent == config.phase_lead and ("@" not in identity or identity == f"{agent}@{config.team}")
        try:
            profile = plugins.resolve(config.plugin.profile, repo)
        except plugins.ProfileUnavailable:
            continue
        ctx = context(config.plugin.profile, repo, config, identity=identity)
        for phase_role in (role, "phase-lead") if lead else (role,):
            lines.extend(profile.session_context(ctx, phase_role))
    return lines
