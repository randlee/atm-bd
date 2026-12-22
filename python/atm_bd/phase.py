"""Phase selection and main repository path helpers."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from atm_bd_types import ErrorId, PhaseConfig, Refusal
from atm_bd_types._native import load_phase_config

from . import command
from .collectors import Failure, failed
from .command import Err


def _path(repo: Path, phase_name: str) -> Path | Refusal:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", phase_name) or phase_name in {".", ".."}:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="phase must be a single path component")
    return repo / ".atm-bd" / f"phase-{phase_name}.toml"


def _raw(path: Path) -> dict[str, Any] | Refusal:
    try:
        with path.open("rb") as stream:
            return tomllib.load(stream)
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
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
# no code_checkout and refuses with other wording, so queues keeps these; both read the file with _raw, once per run.
CODE_REPO_FIX = "set code_checkout to that repository's primary checkout"


@dataclass(frozen=True)
class Caller:
    team: str
    lead: str


@dataclass(frozen=True)
class PhaseFile:
    root_id: str
    integration_branch: str
    code_checkout: str | None
    caller: Caller


def _bad(what: str, fix: str) -> Failure:
    return Failure("phase", what, fix)


def _read(root: Path, phase: str, missing_fix: str) -> tuple[Path, dict[str, Any]] | Failure:
    path = root / ".atm-bd" / f"phase-{phase}.toml"
    raw = _raw(path)
    if isinstance(raw, Refusal):
        return _bad(raw.message(), missing_fix if not path.exists() else f"repair the TOML in {path}")
    return path, raw


def phase_file(repo_root: str, x: str) -> PhaseFile | Failure:
    """Read the phase identity, dispatch settings, its named plan file and its caller."""
    if not re.fullmatch(r"[a-z0-9]+", x):
        return _bad("phase", "name the phase as lowercase a-z0-9, e.g. bh")
    read = _read(Path(repo_root), x, f"commit .atm-bd/phase-{x}.toml with the plan, or pass the right phase")
    if isinstance(read, Failure):
        return read
    (path, raw), fix = read, f"set code_checkout in {read[0]} to a repository-relative path of the code repository"
    checkout = raw.get("code_checkout")
    if checkout is not None and (not isinstance(checkout, str) or not checkout.strip() or Path(checkout).is_absolute()):
        return _bad("code_checkout", fix)
    for key in ("plan", "root", "integration_branch"):
        if not isinstance(raw.get(key), str) or not raw[key]:
            return _bad(f"{path}: key {key}", f'set {key} = "..." in {path} to a nonempty string')
    if not raw["root"].endswith(f"-phase-{x}") or raw["root"] == f"-phase-{x}":
        return _bad("root", f"set root in {path} to <prefix>-phase-{x}")
    caller = _caller(Path(repo_root), path, raw)
    return (
        caller if isinstance(caller, Failure) else PhaseFile(raw["root"], raw["integration_branch"], checkout, caller)
    )


def code_repository(root: Path, checkout: str | None) -> str | Failure:
    """Resolve the optional code checkout. Owner 12-20 ("option" changes): any origin is accepted; the github
    collector reports a non-GitHub origin itself."""
    try:
        code_root = (root / checkout).resolve() if checkout is not None else root.resolve()
    except (OSError, RuntimeError, ValueError) as error:
        return _bad("code_checkout", f"{CODE_REPO_FIX}: {error}")
    top = command.run_result(("git", "rev-parse", "--show-toplevel"), CODE_REPO_FIX, cwd=code_root)
    if isinstance(top, Err):
        return failed("phase", "git rev-parse", top.error, CODE_REPO_FIX)
    try:
        actual_top = Path(top.value.stdout.strip()).resolve()
    except (OSError, RuntimeError, ValueError) as error:
        return _bad("code_checkout", f"{CODE_REPO_FIX}; could not resolve git toplevel: {error}")
    if actual_top != code_root:
        return _bad("code_checkout", f"{CODE_REPO_FIX}; use the primary checkout at {actual_top}")
    return str(code_root)


def phase_caller(root: Path, phase: str) -> Caller | Failure:
    """The ATM team and identity internal calls use for a phase: the phase file's `team`, else .atm.toml
    `[atm] default_team`, and its `phase-lead`. The caller's ATM_TEAM and ATM_IDENTITY never apply."""
    read = _read(root, phase, f"commit .atm-bd/phase-{phase}.toml with phase-lead and team for phase {phase}")
    return read if isinstance(read, Failure) else _caller(root, *read)


def _caller(root: Path, path: Path, raw: dict[str, Any]) -> Caller | Failure:
    if not isinstance(lead := raw.get("phase-lead"), str) or not lead.strip():
        return _bad("phase-lead", f"set phase-lead in {path} to a nonempty ATM identity")
    team = raw.get("team")
    if team is None:
        try:
            atm = tomllib.loads((root / ".atm.toml").read_text(encoding="utf-8")).get("atm")
        except (OSError, UnicodeDecodeError):
            atm = None
        except tomllib.TOMLDecodeError:
            return _bad(str(root / ".atm.toml"), "correct the repository .atm.toml syntax")
        if not isinstance(team := atm.get("default_team") if isinstance(atm, dict) else None, str) or not team:
            return _bad("team", f'add team = "<ATM team>" to {path}, or set atm.default_team in {root / ".atm.toml"}')
    if not isinstance(team, str) or not team.strip():
        return _bad("team", f"set team in {path} to a nonempty ATM team")
    return Caller(team, lead)
