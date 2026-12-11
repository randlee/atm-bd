# ruff: noqa: BLE001, S110, FURB162
from __future__ import annotations

import json
import os
import subprocess
import sys
import tomllib
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SESSION_SOURCES_CREATE_RECORD = {"startup", "clear"}
_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
_CROCKFORD_DECODE = {char: index for index, char in enumerate(_CROCKFORD)}


def iso_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def safe_str(value: Any) -> str | None:
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return None


def decode_crockford(value: str) -> int:
    decoded = 0
    for char in value.upper():
        if char not in _CROCKFORD_DECODE:
            raise ValueError(f"Invalid Crockford Base32 character: {char}")
        decoded = (decoded << 5) | _CROCKFORD_DECODE[char]
    return decoded


def iso_from_launch_id(launch_id: str | None) -> str | None:
    if not launch_id or len(launch_id) != 26:
        return None
    try:
        timestamp_ms = decode_crockford(launch_id[:10])
        return datetime.fromtimestamp(timestamp_ms / 1000, tz=UTC).isoformat().replace("+00:00", "Z")
    except Exception:
        return None


def timestamp_prefix(iso_timestamp: str) -> str:
    try:
        parsed = datetime.fromisoformat(iso_timestamp.replace("Z", "+00:00"))
        return parsed.strftime("%Y%m%d%H%M%S") + f"{int(parsed.microsecond / 1000):03d}"
    except Exception:
        return iso_timestamp.replace("-", "").replace(":", "").replace("T", "").replace("Z", "")


def find_existing_session_record(sessions_dir: Path, session_id: str) -> Path | None:
    try:
        matches = sorted(sessions_dir.glob(f"*-{session_id}.json"))
    except Exception:
        return None
    return matches[0] if matches else None


def resolve_project_dir(cwd: str) -> Path:
    base = Path(cwd).expanduser().resolve()
    try:
        result = subprocess.run(
            ["git", "-C", str(base), "rev-parse", "--show-toplevel"], check=True, capture_output=True, text=True
        )
        root = result.stdout.strip()
        if root:
            return Path(root).expanduser().resolve()
    except Exception:
        pass
    return base


def find_atm_toml(cwd: str | None) -> tuple[Path | None, Path | None]:
    if not cwd:
        return None, None
    try:
        project_dir = resolve_project_dir(cwd)
    except Exception:
        return None, None
    toml_path = project_dir / ".atm.toml"
    if not toml_path.is_file():
        return project_dir, None
    return project_dir, toml_path


def read_repo_atm_toml(toml_path: Path | None) -> dict[str, Any] | None:
    if toml_path is None:
        return None
    try:
        return tomllib.loads(toml_path.read_text())
    except Exception:
        return None


def load_startup_fragment_file(project_dir: Path, raw_path: str) -> str | None:
    relative_path = raw_path.strip()
    if not relative_path:
        return None
    try:
        candidate = (project_dir / relative_path).resolve()
        candidate.relative_to(project_dir)
    except Exception:
        return None
    if not candidate.is_file():
        return None
    try:
        text = candidate.read_text(encoding="utf-8").strip()
    except Exception:
        return None
    return text or None


def normalize_startup_fragments(value: object, project_dir: Path) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        if text.startswith("@file:"):
            fragment = load_startup_fragment_file(project_dir, text[len("@file:") :])
            return [fragment] if fragment else []
        return [text]
    if isinstance(value, list):
        fragments: list[str] = []
        for item in value:
            fragments.extend(normalize_startup_fragments(item, project_dir))
        return fragments
    return []


def choose_startup_mode(payload: dict[str, Any], source: str) -> str:
    payload_source = safe_str(payload.get("source"))
    if payload_source in {"startup", "resume", "clear", "compact"}:
        return payload_source
    normalized_source = source.strip()
    if normalized_source in {"startup", "resume", "clear", "compact"}:
        return normalized_source
    if normalized_source == "init":
        return "startup"
    return "startup"


def collect_mode_startup_fragments(identity_prompts: dict[str, Any], mode: str, project_dir: Path) -> list[str]:
    exact_fragments: list[str] = []
    grouped_fragments: list[str] = []
    for key, value in identity_prompts.items():
        if not isinstance(key, str) or key == "all":
            continue
        normalized_modes = [part.strip() for part in key.split(",") if part.strip()]
        if mode not in normalized_modes:
            continue
        fragments = normalize_startup_fragments(value, project_dir)
        if len(normalized_modes) == 1 and normalized_modes[0] == mode:
            exact_fragments.extend(fragments)
        else:
            grouped_fragments.extend(fragments)
    return exact_fragments or grouped_fragments


def build_repo_startup_context(
    project_dir: Path | None, atm_config: dict[str, Any] | None, identity: str, source: str, payload: dict[str, Any]
) -> str | None:
    if project_dir is None or not isinstance(atm_config, dict) or not identity:
        return None
    startup_root = atm_config.get("startup")
    if not isinstance(startup_root, dict):
        return None
    identity_prompts = startup_root.get(identity)
    if not isinstance(identity_prompts, dict):
        return None
    mode = choose_startup_mode(payload, source)
    fragments: list[str] = []
    fragments.extend(normalize_startup_fragments(startup_root.get("all"), project_dir))
    fragments.extend(normalize_startup_fragments(identity_prompts.get("all"), project_dir))
    fragments.extend(collect_mode_startup_fragments(identity_prompts, mode, project_dir))
    if not fragments:
        return None
    return "\n".join(fragments)


def run_project_startup_context(project_dir: Path | None, source: str, *, stderr_prefix: str) -> str | None:
    if project_dir is None:
        return None
    startup_script = project_dir / ".startup" / "team-lead"
    if not startup_script.is_file():
        return None
    try:
        result = subprocess.run(
            [sys.executable, str(startup_script), "--mode", source],
            check=False,
            capture_output=True,
            text=True,
            env=os.environ.copy(),
        )
    except Exception as exc:
        sys.stderr.write(f"{stderr_prefix} Failed to run project startup hook: {exc}\n")
        return None
    if result.returncode != 0:
        sys.stderr.write(
            f"{stderr_prefix} Project startup hook failed with exit {result.returncode}: {result.stderr.strip()}\n"
        )
        return None
    output = result.stdout.strip()
    return output or None


def collect_atm_session_record_fields(existing_data: dict[str, Any]) -> dict[str, str]:
    result: dict[str, str] = {}
    atm_team = safe_str(os.environ.get("ATM_TEAM"))
    atm_identity = safe_str(os.environ.get("ATM_IDENTITY"))
    tmux_pane = safe_str(os.environ.get("TMUX_PANE"))
    if atm_team is not None:
        result["atm_team"] = atm_team
    elif existing_data.get("atm_team"):
        result["atm_team"] = existing_data["atm_team"]
    if atm_identity is not None:
        result["atm_identity"] = atm_identity
    elif existing_data.get("atm_identity"):
        result["atm_identity"] = existing_data["atm_identity"]
    if tmux_pane is not None:
        result["tmux_pane"] = tmux_pane
    elif existing_data.get("tmux_pane"):
        result["tmux_pane"] = existing_data["tmux_pane"]
    return result


def build_tmux_pane_warning(
    *, atm_team: str | None, atm_identity: str | None, tmux_pane: str | None, run: Callable[..., Any] = subprocess.run
) -> str | None:
    if not atm_team or not atm_identity or not tmux_pane:
        return None
    try:
        result = run(["atm", "members", "--team", atm_team, "--json"], check=False, capture_output=True, text=True)
    except Exception:
        return None
    if getattr(result, "returncode", 1) != 0:
        return None
    try:
        payload = json.loads(result.stdout)
    except Exception:
        return None
    if not isinstance(payload, dict):
        return None
    members = payload.get("members")
    if not isinstance(members, list):
        return None
    for member in members:
        if not isinstance(member, dict):
            continue
        if str(member.get("name", "")).strip() != atm_identity:
            continue
        recorded_pane = str(member.get("tmux_pane_id", "")).strip()
        if not recorded_pane or recorded_pane == tmux_pane:
            return None
        return (
            f"#warning Tmux pane-id mismatch. TMUX_PANE={tmux_pane}  "
            f"atm pane={recorded_pane}.  use 'atm teams update-member "
            f"{atm_team} {atm_identity} --pane-id {tmux_pane}' to fix and "
            "restore cross-team messaging."
        )
    return None


def resolve_session_record_override(project_dir: Path, tool: str, stderr_prefix: str) -> tuple[str | None, Path | None]:
    launch_id = safe_str(os.environ.get("SC_LAUNCH_ID"))
    record_raw = safe_str(os.environ.get("SC_SESSION_RECORD"))
    if not launch_id or not record_raw:
        return None, None
    try:
        record_path = Path(record_raw).expanduser()
        if not record_path.is_absolute():
            raise ValueError("SC_SESSION_RECORD must be absolute")
        record_path = record_path.resolve()
        record_path.relative_to((project_dir / ".sc" / "sessions" / tool).resolve())
        if record_path.suffix != ".json":
            raise ValueError("SC_SESSION_RECORD must end in .json")
        return launch_id, record_path
    except Exception as exc:
        sys.stderr.write(f"[{stderr_prefix}] Ignoring invalid session record override: {exc}\n")
        return None, None


def write_session_record(
    data: dict[str, Any],
    session_id: str,
    source: str,
    project_dir: Path,
    tool: str,
    launch_id_override: str | None,
    record_path_override: Path | None,
) -> None:
    sessions_dir = project_dir / ".sc" / "sessions" / tool
    sessions_dir.mkdir(parents=True, exist_ok=True)
    now = iso_now()
    existing_path = record_path_override or find_existing_session_record(sessions_dir, session_id)
    existing_data: dict[str, Any] = {}
    if existing_path and existing_path.exists():
        try:
            loaded = json.loads(existing_path.read_text())
            if isinstance(loaded, dict):
                existing_data = loaded
        except Exception:
            existing_data = {}
    started_at = safe_str(existing_data.get("started_at")) or iso_from_launch_id(launch_id_override) or now
    launch_id = launch_id_override or safe_str(existing_data.get("launch_id")) or f"{tool}-{session_id}"
    record_path = existing_path or (sessions_dir / f"{timestamp_prefix(started_at)}-{session_id}.json")
    record = {
        "launch_id": launch_id,
        "tool": tool,
        "native_session_id": session_id,
        "project_dir": str(project_dir),
        "cwd": safe_str(data.get("cwd")),
        "transcript_path": safe_str(data.get("transcript_path")),
        "source": source,
        "launcher": f"global-{tool}-session-start-hook",
        "mode": "interactive" if tool == "claude" else existing_data.get("mode") or "unknown",
        "status": existing_data.get("status") or "started",
        "started_at": started_at,
        "updated_at": now,
    }
    for key in ("agent_id", "agent_type", "description") if tool == "claude" else ("model", "description"):
        value = safe_str(data.get(key)) or existing_data.get(key)
        if value:
            record[key] = value
    record.update(collect_atm_session_record_fields(existing_data))
    for key in ("end_time", "report_path", "exit_code", "error"):
        value = existing_data.get(key)
        if value or (key == "exit_code" and value is not None):
            record[key] = value
    tmp_path = record_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    tmp_path.replace(record_path)
