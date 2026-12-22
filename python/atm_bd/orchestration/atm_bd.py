"""Copied from atm-bd-orchestration atm_bd_console/atm_bd.py @9ab8be433: only what queues reads.
Schema change for atm-bd-lite: the phase file carries no orchestration templates or sprint plan rows."""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from ..command import ConfigInvalid, Err, IoFailed, NotFound, Ok, ParseFailed, Result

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
        return Err(ConfigInvalid("config_invalid", "phase-lead", repr(lead), f"set phase-lead in {path} to a nonempty ATM identity"))
    code_checkout = raw.get("code_checkout")
    if code_checkout is not None and (not isinstance(code_checkout, str) or not code_checkout.strip()
                                      or Path(code_checkout).is_absolute()):
        return Err(ConfigInvalid("config_invalid", "code_checkout", repr(code_checkout),
                                 f"set code_checkout in {path} to a repository-relative path of the code repository"))
    for key in PHASE_KEYS:
        if key not in raw:
            return Err(NotFound("not_found", f"{path}: key {key}", f"add {key} = \"...\" to {path}"))
        if not isinstance(raw[key], str) or not raw[key]:
            fix = f"set {key} in {path} to a nonempty string"
            return Err(ConfigInvalid("config_invalid", key, repr(raw[key]), fix))
    root_id = raw["root"]
    if not root_id.endswith(f"-phase-{x}") or root_id == f"-phase-{x}":
        return Err(ConfigInvalid("config_invalid", "root", root_id, f"set root in {path} to <prefix>-phase-{x}"))
    return Ok(PhaseFile(x, root_id, f"phase-{x}", lead.strip(), code_checkout))
