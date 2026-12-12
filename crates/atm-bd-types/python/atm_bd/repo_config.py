"""The repository configuration shared by profile implementations."""

import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path

import tomlkit
from atm_bd_types import ErrorId, Refusal

from . import __version__
from .cron_errors import CronFailure


class RepoConfigFailure(CronFailure):
    """A typed, actionable repository configuration refusal."""


@dataclass(frozen=True)
class RepoConfig:
    bead_prefix: str


def _prefix(repo: Path) -> str:
    try:
        result = subprocess.run(
            ["bd", "config", "get", "issue_prefix"], cwd=repo, capture_output=True, text=True, check=False, timeout=8
        )
        if result.returncode or not result.stdout.strip():
            raise ValueError((result.stderr or "issue prefix is missing").strip())
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        raise RepoConfigFailure(
            Refusal(ErrorId.PHASE_BEADS_INVALID),
            formatted=(
                f"PHASE_BEADS_INVALID: bd config get issue_prefix: {error}. "
                "Initialize Beads or set the issue prefix with `bd config set issue_prefix <prefix>`, "
                "then run `bd config get issue_prefix` and retry atm-bd install."
            ),
        ) from error


def write_install_config(repo: Path) -> None:
    prefix = _prefix(repo)
    record = repo / ".atm-bd" / "installed.toml"
    doc = tomlkit.parse(record.read_text(encoding="utf-8")) if record.exists() else tomlkit.document()
    section = doc.setdefault("atm-bd", tomlkit.table())
    section.pop("bead_prefix", None)
    section["version"] = __version__
    section["bead_prefix"] = prefix
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(tomlkit.dumps(doc), encoding="utf-8")


def repo_config(repo: Path) -> RepoConfig:
    """Read the shared, typed values written by `atm-bd install`."""
    path = repo / ".atm-bd" / "installed.toml"
    try:
        section = tomllib.loads(path.read_text(encoding="utf-8"))["atm-bd"]
        prefix = section["bead_prefix"]
        if not isinstance(prefix, str) or not prefix:
            raise ValueError("bead_prefix must be a nonempty string")
        return RepoConfig(prefix)
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise RepoConfigFailure(
            Refusal(ErrorId.PHASE_CONFIG_INVALID),
            formatted=(f"PHASE_CONFIG_INVALID: {path}: {error}. Run `atm-bd install <profile> --repo {repo}`."),
        ) from error
