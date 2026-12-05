#!/usr/bin/env python3
"""Global SessionStart hook for Codex."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, "/Users/randlee/.scripts")

from session_start_shared import (  # noqa: E402
    SESSION_SOURCES_CREATE_RECORD,
    build_repo_startup_context,
    build_tmux_pane_warning,
    collect_atm_session_record_fields,
    find_atm_toml,
    iso_from_launch_id,
    iso_now,
    read_repo_atm_toml,
    run_project_startup_context,
    safe_str,
    timestamp_prefix,
)


def resolve_atm_context(atm_config: dict[str, Any] | None) -> tuple[str, str, str]:
    env_team = safe_str(os.environ.get("ATM_TEAM")) or ""
    env_identity = safe_str(os.environ.get("ATM_IDENTITY")) or ""
    default_team = env_team
    identity = env_identity
    welcome_message = ""

    if isinstance(atm_config, dict):
        section: dict[str, Any] = {}
        for key in ("atm", "core"):
            candidate = atm_config.get(key)
            if isinstance(candidate, dict):
                section = candidate
                break
        if not default_team:
            default_team = safe_str(section.get("default_team")) or ""
        welcome_message = safe_str(section.get("welcome-message")) or ""

    return default_team, identity, welcome_message


def resolve_session_record_override(project_dir: Path) -> tuple[str | None, Path | None]:
    launch_id = safe_str(os.environ.get("SC_LAUNCH_ID"))
    record_raw = safe_str(os.environ.get("SC_SESSION_RECORD"))
    if not launch_id or not record_raw:
        return None, None

    try:
        record_path = Path(record_raw).expanduser()
        if not record_path.is_absolute():
            raise ValueError("SC_SESSION_RECORD must be absolute")
        record_path = record_path.resolve()
        allowed_root = (project_dir / ".sc" / "sessions" / "codex").resolve()
        record_path.relative_to(allowed_root)
        if record_path.suffix != ".json":
            raise ValueError("SC_SESSION_RECORD must end in .json")
        return launch_id, record_path
    except Exception as exc:
        sys.stderr.write(f"[codex-hook] Ignoring invalid session record override: {exc}\n")
        return None, None


def find_existing_session_record(sessions_dir: Path, session_id: str) -> Path | None:
    try:
        matches = sorted(sessions_dir.glob(f"*-{session_id}.json"))
    except Exception:
        return None
    return matches[0] if matches else None


def write_idle_marker(
    *,
    project_dir: Path | None,
    cwd: str | None,
    session_id: str,
    team: str,
    identity: str,
    source: str,
) -> None:
    if project_dir is None or not identity:
        return

    now = iso_now()
    sessions_dir = project_dir / ".sc" / "sessions" / "codex"
    sessions_dir.mkdir(parents=True, exist_ok=True)
    idle_path = sessions_dir / f"idle-{identity}.json"
    active_path = sessions_dir / f"active-{identity}.json"
    payload = {
        "state": "idle",
        "idle_since": now,
        "updated_at": now,
        "atm_identity": identity,
        "atm_team": team or None,
        "project_dir": str(project_dir),
        "cwd": cwd,
        "session_id": session_id or None,
        "source": source,
        "hook_event_name": "SessionStart",
    }
    tmp_path = idle_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    tmp_path.replace(idle_path)
    active_path.unlink(missing_ok=True)


def write_project_session_record(data: dict[str, Any], session_id: str, source: str) -> None:
    if source not in SESSION_SOURCES_CREATE_RECORD or not session_id:
        return

    cwd = safe_str(data.get("cwd"))
    if not cwd:
        return

    try:
        project_dir, _toml_path = find_atm_toml(cwd)
        if project_dir is None:
            return
        sessions_dir = project_dir / ".sc" / "sessions" / "codex"
        sessions_dir.mkdir(parents=True, exist_ok=True)
        launch_id_override, record_path_override = resolve_session_record_override(project_dir)

        now = iso_now()
        transcript_path = safe_str(data.get("transcript_path"))
        model = safe_str(data.get("model"))
        description = safe_str(data.get("description"))

        existing_path = record_path_override or find_existing_session_record(sessions_dir, session_id)
        existing_data: dict[str, Any] = {}
        if existing_path and existing_path.exists():
            try:
                loaded = json.loads(existing_path.read_text())
                if isinstance(loaded, dict):
                    existing_data = loaded
            except Exception:
                existing_data = {}

        started_at = (
            safe_str(existing_data.get("started_at"))
            or iso_from_launch_id(launch_id_override)
            or now
        )
        launch_id = launch_id_override or safe_str(existing_data.get("launch_id")) or f"codex-{session_id}"
        record_path = existing_path or (sessions_dir / f"{timestamp_prefix(started_at)}-{session_id}.json")

        record = {
            "launch_id": launch_id,
            "tool": "codex",
            "native_session_id": session_id,
            "project_dir": str(project_dir),
            "cwd": cwd,
            "transcript_path": transcript_path,
            "source": source,
            "launcher": "global-codex-session-start-hook",
            "mode": existing_data.get("mode") or "unknown",
            "status": existing_data.get("status") or "started",
            "started_at": started_at,
            "updated_at": now,
        }
        if model is not None:
            record["model"] = model
        elif existing_data.get("model"):
            record["model"] = existing_data["model"]
        if description is not None:
            record["description"] = description
        elif existing_data.get("description"):
            record["description"] = existing_data["description"]
        record.update(collect_atm_session_record_fields(existing_data))
        if existing_data.get("end_time"):
            record["end_time"] = existing_data["end_time"]
        if existing_data.get("report_path"):
            record["report_path"] = existing_data["report_path"]
        if existing_data.get("exit_code") is not None:
            record["exit_code"] = existing_data["exit_code"]
        if existing_data.get("error"):
            record["error"] = existing_data["error"]

        tmp_path = record_path.with_suffix(".json.tmp")
        tmp_path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
        tmp_path.replace(record_path)
    except Exception as exc:
        sys.stderr.write(f"[codex-hook] Failed to write project session record: {exc}\n")


def build_hook_output(
    session_id: str,
    source: str,
    startup_context: str | None,
    default_team: str,
    identity: str,
    welcome_message: str,
) -> dict[str, Any]:
    lines: list[str] = []
    if session_id:
        if source == "clear":
            lines.append(f"SESSION_ID={session_id} (starting fresh after clear)")
        elif source == "resume":
            lines.append(f"SESSION_ID={session_id} (resumed session)")
        else:
            lines.append(f"SESSION_ID={session_id} (starting fresh)")
    else:
        lines.append("SESSION_ID unavailable")

    if default_team:
        lines.append(f"ATM team: {default_team}")
    if identity:
        lines.append(f"ATM identity: {identity}")
    if welcome_message:
        lines.append(f"Welcome: {welcome_message}")
    if startup_context:
        lines.extend(["", startup_context])

    return {
        "continue": True,
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": "\n".join(lines),
        },
    }


def main() -> int:
    raw_text = sys.stdin.read()
    try:
        data = json.loads(raw_text)
        if not isinstance(data, dict):
            data = {}
    except Exception:
        data = {}

    session_id = safe_str(data.get("session_id")) or ""
    source = safe_str(data.get("source")) or "startup"
    cwd = safe_str(data.get("cwd"))
    project_dir, toml_path = find_atm_toml(cwd)
    atm_config = read_repo_atm_toml(toml_path)
    default_team, identity, welcome_message = resolve_atm_context(atm_config)

    write_project_session_record(data, session_id, source)
    write_idle_marker(
        project_dir=project_dir,
        cwd=cwd,
        session_id=session_id,
        team=default_team,
        identity=identity,
        source=source,
    )
    startup_context = build_repo_startup_context(project_dir, atm_config, identity, source, data)
    if startup_context is None:
        startup_context = run_project_startup_context(
            project_dir,
            source,
            stderr_prefix="[codex-hook]",
        )
    tmux_pane_warning = build_tmux_pane_warning(
        atm_team=safe_str(os.environ.get("ATM_TEAM")),
        atm_identity=safe_str(os.environ.get("ATM_IDENTITY")),
        tmux_pane=safe_str(os.environ.get("TMUX_PANE")),
    )
    if tmux_pane_warning:
        startup_context = (
            tmux_pane_warning
            if startup_context is None
            else f"{startup_context}\n{tmux_pane_warning}"
        )

    try:
        json.dump(
            build_hook_output(
                session_id,
                source,
                startup_context,
                default_team,
                identity,
                welcome_message,
            ),
            sys.stdout,
        )
        sys.stdout.write("\n")
    except Exception as exc:
        sys.stderr.write(f"[codex-hook] Failed to emit hook output: {exc}\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
