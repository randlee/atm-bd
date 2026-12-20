"""Copied from atm-bd-orchestration atm_bd_console/config.py @9ab8be433: only what queues reads."""

from __future__ import annotations
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .result import ConfigInvalid, Err, IoFailed, NotFound, Ok, ParseFailed, Result


def _team(root: Path) -> Result[str]:
    path = root / ".atm.toml"
    try:
        values = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as error:
        return Err(IoFailed("io_failed", str(path), str(error), "restore the repository .atm.toml"))
    except tomllib.TOMLDecodeError as error:
        return Err(ConfigInvalid("config_invalid", str(path), str(error), "correct the repository .atm.toml syntax"))
    atm = values.get("atm") if isinstance(values, dict) else None
    team = atm.get("default_team") if isinstance(atm, dict) else None
    if not isinstance(team, str) or not team:
        return Err(
            ConfigInvalid(
                "config_invalid",
                "atm.default_team",
                repr(team),
                "set atm.default_team in .atm.toml to a nonempty team name",
            )
        )
    return Ok(team)


@dataclass(frozen=True)
class Caller:
    team: str
    lead: str


def phase_caller(root: Path, phase: str) -> Result[Caller]:
    """The ATM team and identity internal calls use for a phase: the phase file's `team`, else .atm.toml
    `[atm] default_team`, and its `lead`. The caller's ATM_TEAM and ATM_IDENTITY never apply."""
    path = root / ".atm-bd" / f"phase-{phase}.toml"
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Err(NotFound("not_found", str(path), f"commit {path} with phase-lead and team for phase {phase}"))
    except (OSError, UnicodeDecodeError) as error:
        return Err(IoFailed("io_failed", str(path), str(error), f"make {path} readable"))
    except tomllib.TOMLDecodeError as error:
        return Err(ParseFailed("parse_failed", str(path), str(error), f"repair the TOML in {path}"))
    lead = raw.get("phase-lead")
    if not isinstance(lead, str) or not lead.strip():
        return Err(
            ConfigInvalid(
                "config_invalid", "phase-lead", repr(lead), f"set phase-lead in {path} to a nonempty ATM identity"
            )
        )
    team = raw.get("team")
    if team is None:
        fallback = _team(root)
        if isinstance(fallback, Err):
            error = fallback.error
            if isinstance(error, IoFailed) or getattr(error, "key", None) == "atm.default_team":
                return Err(
                    ConfigInvalid(
                        "config_invalid",
                        "team",
                        getattr(error, "value", "unset"),
                        f'add team = "<ATM team>" to {path}, or set atm.default_team in {root / ".atm.toml"}',
                    )
                )
            return fallback
        team = fallback.value
    if not isinstance(team, str) or not team.strip():
        return Err(ConfigInvalid("config_invalid", "team", repr(team), f"set team in {path} to a nonempty ATM team"))
    return Ok(Caller(team, lead))
