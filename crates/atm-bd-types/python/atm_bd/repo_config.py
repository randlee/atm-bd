"""The repository configuration shared by profile implementations."""

import subprocess
from pathlib import Path

import tomlkit
from atm_bd_types import ErrorId, Refusal

from . import __version__
from .cron_errors import CronFailure


class RepoConfigFailure(CronFailure):
    """A typed, actionable repository configuration refusal."""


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
