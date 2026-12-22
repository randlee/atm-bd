"""Copied from atm-bd-orchestration atm_bd_console/config.py @9ab8be433: only what queues reads."""
from __future__ import annotations
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from .. import command
from ..command import ConfigInvalid, Err, IoFailed, NotFound, Ok, ParseFailed, Result

CODE_REPO_FIX = "set code_checkout to that repository's primary checkout"


def _github_repo(origin: str) -> str | None:
    """Extract owner/repo from a GitHub HTTPS, SSH, or SCP-style origin URL."""
    scp = re.fullmatch(r"git@github\.com:([^/]+)/([^/]+)", origin)
    if scp:
        owner, name = scp.groups()
    else:
        parsed = urlsplit(origin)
        if parsed.hostname is None or parsed.hostname.lower() != "github.com":
            return None
        parts = parsed.path.strip("/").split("/")
        if len(parts) != 2:
            return None
        owner, name = parts
    name = name.removesuffix(".git")
    if not owner or not name or any(char.isspace() for char in owner + name):
        return None
    return f"{owner}/{name}"


def code_repository(root: Path, checkout: str | None) -> Result[tuple[str, str]]:
    """Resolve the optional code checkout and its explicit GitHub repository identity."""
    try:
        code_root = (root / checkout).resolve() if checkout is not None else root.resolve()
    except (OSError, RuntimeError, ValueError) as error:
        return Err(ConfigInvalid("config_invalid", "code_checkout", repr(checkout),
                                 f"{CODE_REPO_FIX}: {error}"))
    fix = f"{CODE_REPO_FIX}; origin must be a GitHub repository URL"
    top = command.run_result(("git", "rev-parse", "--show-toplevel"), fix, cwd=code_root)
    if isinstance(top, Err):
        return top
    try:
        actual_top = Path(top.value.stdout.strip()).resolve()
    except (OSError, RuntimeError, ValueError) as error:
        return Err(ConfigInvalid("config_invalid", "code_checkout", str(code_root),
                                 f"{CODE_REPO_FIX}; could not resolve git toplevel: {error}"))
    if actual_top != code_root:
        return Err(ConfigInvalid("config_invalid", "code_checkout", str(code_root),
                                 f"{CODE_REPO_FIX}; use the primary checkout at {actual_top}"))
    origin_result = command.run_result(("git", "remote", "get-url", "origin"), fix, cwd=code_root)
    if isinstance(origin_result, Err):
        return origin_result
    origin = origin_result.value.stdout.strip()
    repo = _github_repo(origin)
    if repo is None:
        return Err(ConfigInvalid("config_invalid", "code_checkout.origin", repr(origin),
                                 "set origin in the code checkout to a GitHub repository URL such as "
                                 "https://github.com/owner/repo.git"))
    return Ok((str(code_root), repo))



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
        return Err(ConfigInvalid("config_invalid", "atm.default_team", repr(team), "set atm.default_team in .atm.toml to a nonempty team name"))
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
        return Err(ConfigInvalid("config_invalid", "phase-lead", repr(lead), f"set phase-lead in {path} to a nonempty ATM identity"))
    team = raw.get("team")
    if team is None:
        fallback = _team(root)
        if isinstance(fallback, Err):
            error = fallback.error
            if isinstance(error, IoFailed) or getattr(error, "key", None) == "atm.default_team":
                return Err(ConfigInvalid("config_invalid", "team", getattr(error, "value", "unset"),
                                         f"add team = \"<ATM team>\" to {path}, or set atm.default_team in {root / '.atm.toml'}"))
            return fallback
        team = fallback.value
    if not isinstance(team, str) or not team.strip():
        return Err(ConfigInvalid("config_invalid", "team", repr(team), f"set team in {path} to a nonempty ATM team"))
    return Ok(Caller(team, lead))
