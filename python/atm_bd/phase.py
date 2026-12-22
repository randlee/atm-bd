"""Phase selection and main repository path helpers."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from atm_bd_types import ErrorId, PhaseConfig, Refusal
from atm_bd_types._native import load_phase_config

from . import command
from .command import ConfigInvalid, Err, IoFailed, NotFound, Ok, ParseFailed, Result


def _path(repo: Path, phase_name: str) -> Path | Refusal:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", phase_name) or phase_name in {".", ".."}:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="phase must be a single path component")
    return repo / ".atm-bd" / f"phase-{phase_name}.toml"


def _raw(path: Path) -> dict[str, Any] | Refusal:
    try:
        with path.open("rb") as stream:
            return tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError) as error:
        return Refusal(
            ErrorId.PHASE_CONFIG_INVALID,
            cause=f"cannot read {path}: {error}. Fix or restore the phase file, then retry",
        )


def load(repo: Path, phase_name: str, *, allow_missing_phase_lead: bool = False) -> PhaseConfig | Refusal:
    """Load and validate a phase file located in a beads repository."""
    path = _path(repo, phase_name)
    if isinstance(path, Refusal):
        return path
    raw = _raw(path)
    if isinstance(raw, Refusal):
        return raw
    if "hooks" in raw or "cron" in raw or ":" in str((raw.get("plugin") or {}).get("profile")):
        remedy = 'delete [[hooks]] and [[cron]], set profile = "<name>"'
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause=f"{path} is in the old format: {remedy}")
    config = load_phase_config(str(path), allow_missing_phase_lead=allow_missing_phase_lead)
    if isinstance(config, Refusal):
        return config
    if config.phase != phase_name:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="phase field must match the phase filename")
    if not config.team:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="team must be non-empty")
    return config


def load_identity_for_stop(repo: Path, phase_name: str) -> tuple[str, str] | Refusal:
    """Read only phase and team so stop can deregister malformed/legacy configs."""
    path = _path(repo, phase_name)
    if isinstance(path, Refusal):
        return path
    value = _raw(path)
    if isinstance(value, Refusal):
        return value
    phase = value.get("phase")
    team = value.get("team")
    if not isinstance(phase, str) or phase != phase_name:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="phase field must match the phase filename")
    if not isinstance(team, str) or not team:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="team must be non-empty")
    return phase, team


def main_repo(config: Any, registration_cwd: Path) -> Path:
    """Use external_repo when set; otherwise use ATM's registration cwd."""
    value = config.external_repo
    if not value:
        return registration_cwd
    path = Path(value).expanduser()
    return (registration_cwd / path).resolve() if not path.is_absolute() else path.resolve()


# Phase m, owner: "There shouldn't be a folder called 'orchestration'". Below: queues' phase-file read and team/lead
# lookup, copied from orchestration/atm_bd.py and config.py (atm-bd-orchestration @9ab8be433). load() above returns
# no code_checkout and refuses with other wording, so queues keeps these.
PHASE_DIR = ".atm-bd"
PHASE_KEYS = ("plan", "root", "integration_branch")
PHASE_ID = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class PhaseFile:
    phase: str
    root_id: str
    label: str
    lead: str
    code_checkout: str | None = None


def _read(path: Path, fix: str) -> Result[str]:
    try:
        return Ok(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Err(NotFound("not_found", str(path), fix))
    except (OSError, UnicodeDecodeError) as error:
        return Err(IoFailed("io_failed", str(path), str(error), f"make {path} readable"))


def phase_file(repo_root: str, x: str) -> Result[PhaseFile]:
    """Read the phase identity, dispatch settings, and its named plan file."""
    if not PHASE_ID.fullmatch(x):
        return Err(ConfigInvalid("config_invalid", "phase", x, "name the phase as lowercase a-z0-9, e.g. bh"))
    path = Path(repo_root) / PHASE_DIR / f"phase-{x}.toml"
    text = _read(path, f"commit {PHASE_DIR}/phase-{x}.toml with the plan, or pass the right phase")
    if isinstance(text, Err):
        return text
    try:
        raw = tomllib.loads(text.value)
    except tomllib.TOMLDecodeError as error:
        return Err(ParseFailed("parse_failed", str(path), str(error), f"repair the TOML in {path}"))
    lead = raw.get("phase-lead")
    if not isinstance(lead, str) or not lead.strip():
        return Err(
            ConfigInvalid(
                "config_invalid", "phase-lead", repr(lead), f"set phase-lead in {path} to a nonempty ATM identity"
            )
        )
    code_checkout = raw.get("code_checkout")
    if code_checkout is not None and (
        not isinstance(code_checkout, str) or not code_checkout.strip() or Path(code_checkout).is_absolute()
    ):
        return Err(
            ConfigInvalid(
                "config_invalid",
                "code_checkout",
                repr(code_checkout),
                f"set code_checkout in {path} to a repository-relative path of the code repository",
            )
        )
    for key in PHASE_KEYS:
        if key not in raw:
            return Err(NotFound("not_found", f"{path}: key {key}", f'add {key} = "..." to {path}'))
        if not isinstance(raw[key], str) or not raw[key]:
            fix = f"set {key} in {path} to a nonempty string"
            return Err(ConfigInvalid("config_invalid", key, repr(raw[key]), fix))
    root_id = raw["root"]
    if not root_id.endswith(f"-phase-{x}") or root_id == f"-phase-{x}":
        return Err(ConfigInvalid("config_invalid", "root", root_id, f"set root in {path} to <prefix>-phase-{x}"))
    return Ok(PhaseFile(x, root_id, f"phase-{x}", lead.strip(), code_checkout))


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
        return Err(ConfigInvalid("config_invalid", "code_checkout", repr(checkout), f"{CODE_REPO_FIX}: {error}"))
    fix = f"{CODE_REPO_FIX}; origin must be a GitHub repository URL"
    top = command.run_result(("git", "rev-parse", "--show-toplevel"), fix, cwd=code_root)
    if isinstance(top, Err):
        return top
    try:
        actual_top = Path(top.value.stdout.strip()).resolve()
    except (OSError, RuntimeError, ValueError) as error:
        return Err(
            ConfigInvalid(
                "config_invalid",
                "code_checkout",
                str(code_root),
                f"{CODE_REPO_FIX}; could not resolve git toplevel: {error}",
            )
        )
    if actual_top != code_root:
        return Err(
            ConfigInvalid(
                "config_invalid",
                "code_checkout",
                str(code_root),
                f"{CODE_REPO_FIX}; use the primary checkout at {actual_top}",
            )
        )
    origin_result = command.run_result(("git", "remote", "get-url", "origin"), fix, cwd=code_root)
    if isinstance(origin_result, Err):
        return origin_result
    origin = origin_result.value.stdout.strip()
    repo = _github_repo(origin)
    if repo is None:
        return Err(
            ConfigInvalid(
                "config_invalid",
                "code_checkout.origin",
                repr(origin),
                "set origin in the code checkout to a GitHub repository URL such as https://github.com/owner/repo.git",
            )
        )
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
