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
from .command import Err, Ok, Problem, Result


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
# no code_checkout and refuses with other wording, so queues keeps these. Layer 9 (owner: "clean the collectors"):
# one TOML read (_toml) and one lead check (_lead) for both; integration_branch comes with the phase file.
CODE_REPO_FIX = "set code_checkout to that repository's primary checkout"


@dataclass(frozen=True)
class PhaseFile:
    root_id: str
    integration_branch: str
    code_checkout: str | None = None


def _bad(kind: str, detail: str, fix: str) -> Err:
    return Err(Problem(kind, detail, fix))


def _toml(path: Path, missing_fix: str) -> Result[dict[str, Any]]:
    """The one phase-file read and its one lead check: the parsed TOML or the error naming its fix."""
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return _bad("not_found", str(path), missing_fix)
    except (OSError, UnicodeDecodeError) as error:
        return _bad("io_failed", str(error), f"make {path} readable")
    except tomllib.TOMLDecodeError as error:
        return _bad("parse_failed", f"{path}: {error}", f"repair the TOML in {path}")
    if not isinstance(lead := raw.get("phase-lead"), str) or not lead.strip():
        return _bad("config_invalid", "phase-lead", f"set phase-lead in {path} to a nonempty ATM identity")
    return Ok(raw)


def phase_file(repo_root: str, x: str) -> Result[PhaseFile]:
    """Read the phase identity, dispatch settings, and its named plan file."""
    if not re.fullmatch(r"[a-z0-9]+", x):
        return _bad("config_invalid", "phase", "name the phase as lowercase a-z0-9, e.g. bh")
    path = Path(repo_root) / ".atm-bd" / f"phase-{x}.toml"
    raw = _toml(path, f"commit .atm-bd/phase-{x}.toml with the plan, or pass the right phase")
    if isinstance(raw, Err):
        return raw
    raw, fix = raw.value, f"set code_checkout in {path} to a repository-relative path of the code repository"
    checkout = raw.get("code_checkout")
    if checkout is not None and (not isinstance(checkout, str) or not checkout.strip() or Path(checkout).is_absolute()):
        return _bad("config_invalid", "code_checkout", fix)
    for key in ("plan", "root", "integration_branch"):
        if key not in raw:
            return _bad("not_found", f"{path}: key {key}", f'add {key} = "..." to {path}')
        if not isinstance(raw[key], str) or not raw[key]:
            return _bad("config_invalid", key, f"set {key} in {path} to a nonempty string")
    if not raw["root"].endswith(f"-phase-{x}") or raw["root"] == f"-phase-{x}":
        return _bad("config_invalid", "root", f"set root in {path} to <prefix>-phase-{x}")
    return Ok(PhaseFile(raw["root"], raw["integration_branch"], checkout))


def _github_repo(origin: str) -> str | None:
    """Extract owner/repo from a GitHub HTTPS, SSH, or SCP-style origin URL."""
    scp, parsed = re.fullmatch(r"git@github\.com:([^/]+)/([^/]+)", origin), urlsplit(origin)
    parts = parsed.path.strip("/").split("/")
    if not scp and ((parsed.hostname or "").lower() != "github.com" or len(parts) != 2):
        return None
    owner, name = scp.groups() if scp else parts
    name = name.removesuffix(".git")
    return None if not owner or not name or any(char.isspace() for char in owner + name) else f"{owner}/{name}"


def code_repository(root: Path, checkout: str | None) -> Result[tuple[str, str]]:
    """Resolve the optional code checkout and its explicit GitHub repository identity."""
    try:
        code_root = (root / checkout).resolve() if checkout is not None else root.resolve()
    except (OSError, RuntimeError, ValueError) as error:
        return _bad("config_invalid", "code_checkout", f"{CODE_REPO_FIX}: {error}")
    fix = f"{CODE_REPO_FIX}; origin must be a GitHub repository URL"
    top = command.run_result(("git", "rev-parse", "--show-toplevel"), fix, cwd=code_root)
    if isinstance(top, Err):
        return top
    try:
        actual_top = Path(top.value.stdout.strip()).resolve()
    except (OSError, RuntimeError, ValueError) as error:
        return _bad("config_invalid", "code_checkout", f"{CODE_REPO_FIX}; could not resolve git toplevel: {error}")
    if actual_top != code_root:
        return _bad("config_invalid", "code_checkout", f"{CODE_REPO_FIX}; use the primary checkout at {actual_top}")
    origin = command.run_result(("git", "remote", "get-url", "origin"), fix, cwd=code_root)
    if isinstance(origin, Err):
        return origin
    if (repo := _github_repo(origin.value.stdout.strip())) is None:
        fix = "set origin in the code checkout to a GitHub repository URL such as https://github.com/owner/repo.git"
        return _bad("config_invalid", "code_checkout.origin", fix)
    return Ok((str(code_root), repo))


@dataclass(frozen=True)
class Caller:
    team: str
    lead: str


def phase_caller(root: Path, phase: str) -> Result[Caller]:
    """The ATM team and identity internal calls use for a phase: the phase file's `team`, else .atm.toml
    `[atm] default_team`, and its `lead`. The caller's ATM_TEAM and ATM_IDENTITY never apply."""
    path = root / ".atm-bd" / f"phase-{phase}.toml"
    raw = _toml(path, f"commit {path} with phase-lead and team for phase {phase}")
    if isinstance(raw, Err):
        return raw
    team = raw.value.get("team")
    if team is None:
        try:
            atm = tomllib.loads((root / ".atm.toml").read_text(encoding="utf-8")).get("atm")
        except (OSError, UnicodeDecodeError):
            atm = None
        except tomllib.TOMLDecodeError:
            return _bad("config_invalid", str(root / ".atm.toml"), "correct the repository .atm.toml syntax")
        if not isinstance(team := atm.get("default_team") if isinstance(atm, dict) else None, str) or not team:
            fix = f'add team = "<ATM team>" to {path}, or set atm.default_team in {root / ".atm.toml"}'
            return _bad("config_invalid", "team", fix)
    if not isinstance(team, str) or not team.strip():
        return _bad("config_invalid", "team", f"set team in {path} to a nonempty ATM team")
    return Ok(Caller(team, raw.value["phase-lead"]))
