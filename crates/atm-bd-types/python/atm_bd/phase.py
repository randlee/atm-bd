"""Phase selection and main repository path helpers."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any

from atm_bd_types import ErrorId, PhaseConfig, Refusal
from atm_bd_types._native import load_phase_config

from atm_bd.cron_errors import CronFailure


def _path(repo: Path, phase_name: str) -> Path | Refusal:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", phase_name) or phase_name in {".", ".."}:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="phase must be a single path component")
    return repo / ".atm-bd" / f"phase-{phase_name}.toml"


def _raw(path: Path) -> dict[str, Any]:
    try:
        with path.open("rb") as stream:
            return tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def load(repo: Path, phase_name: str, *, allow_missing_phase_lead: bool = False) -> PhaseConfig | Refusal:
    """Load and validate a phase file located in a beads repository."""
    path = _path(repo, phase_name)
    if isinstance(path, Refusal):
        return path
    raw = _raw(path)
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
    try:
        with path.open("rb") as stream:
            value = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError) as error:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause=f"cannot read {path}: {error}")
    phase = value.get("phase")
    team = value.get("team")
    if not isinstance(phase, str) or phase != phase_name:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="phase field must match the phase filename")
    if not isinstance(team, str) or not team:
        return Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="team must be non-empty")
    return phase, team


GH_PROVIDER: dict[str, Any] = {  # a phase file without [provider] keeps these (D-CRON-1, abd-d8h)
    "head": ["gh", "pr", "view", "{pr}", "--json", "headRefOid", "--jq", ".headRefOid"],
    "checks": ["gh", "pr", "view", "{pr}", "--json", "statusCheckRollup", "--jq", "[.statusCheckRollup[] | .conclusion // .state // .status]"],
    "repo_args": ["--repo", "{repo}"],
    "failing": ["failure", "error", "cancelled", "timed_out", "action_required"], "passing": ["success", "neutral", "skipped"],
    "pending": ["pending", "queued", "in_progress", "expected", "waiting", "requested", ""],
    "create": "gh pr create --base '{base}' --head '{head}' --title '{title}' --body-file '{body_file}'",
}  # fmt: skip


def provider(repo: Path, phase_name: str) -> dict[str, Any]:
    """The phase file's shared [provider] section, gh when absent; write a literal brace as {{ or }}."""
    if (section := _raw(path := repo / ".atm-bd" / f"phase-{phase_name}.toml").get("provider")) is None:
        return GH_PROVIDER
    for key, shape in [*((k, "an array of strings") for k in ("head", "checks", "failing", "pending", "passing")), ("create", "a string")]:  # fmt: skip
        value = section.get(key) if isinstance(section, dict) else None
        if not (isinstance(value, str) if key == "create" else isinstance(value, list) and all(isinstance(v, str) for v in value)):  # fmt: skip
            remedy = f"Set [provider] {key} to {shape} in {path}, or delete [provider] to use gh."
            raise CronFailure(Refusal(ErrorId.PHASE_CONFIG_INVALID, cause=f"[provider] {key} must be {shape}"), remedy)
    return section


def root_hint(path: Path) -> str | None:
    """Read a phase root even when another shared config field is invalid."""
    plugin = _raw(path).get("plugin")
    root = plugin.get("root") if isinstance(plugin, dict) else None
    return root if isinstance(root, str) else None


def task_phase(bead: Any, request: Any, phases: dict[str, Any]) -> str:
    """Use metadata.phase_bead to select a close phase, falling back to request phase."""
    root = bead.phase
    if root is not None:
        return next((name for name, config in phases.items() if config.plugin.settings.get("root") == root), "")
    return request.phase


def main_repo(config: Any, registration_cwd: Path) -> Path:
    """Use external_repo when set; otherwise use ATM's registration cwd."""
    value = config.external_repo
    if not value:
        return registration_cwd
    path = Path(value).expanduser()
    return (registration_cwd / path).resolve() if not path.is_absolute() else path.resolve()
