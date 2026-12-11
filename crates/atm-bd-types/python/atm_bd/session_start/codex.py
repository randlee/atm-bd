# ruff: noqa: BLE001
"""Global SessionStart hook for Codex."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from .session_start_shared import (
    SESSION_SOURCES_CREATE_RECORD,
    build_repo_startup_context,
    build_tmux_pane_warning,
    find_atm_toml,
    iso_now,
    read_repo_atm_toml,
    run_project_startup_context,
    safe_str,
    write_session_record,
)
from .session_start_shared import resolve_session_record_override as shared_record_override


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


def resolve_session_record_override(project_dir: Path, tool: str = "codex") -> tuple[str | None, Path | None]:
    return shared_record_override(project_dir, tool, "codex-hook")


def write_idle_marker(
    *,
    project_dir: Path | None,
    cwd: str | None,
    session_id: str,
    team: str,
    identity: str,
    source: str,
    tool: str = "codex",
) -> None:
    if project_dir is None or not identity:
        return

    now = iso_now()
    sessions_dir = project_dir / ".sc" / "sessions" / tool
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


def write_project_session_record(data: dict[str, Any], session_id: str, source: str, tool: str = "codex") -> None:
    if source not in SESSION_SOURCES_CREATE_RECORD or not session_id:
        return
    cwd = safe_str(data.get("cwd"))
    if not cwd:
        return
    try:
        project_dir, _toml_path = find_atm_toml(cwd)
        if project_dir is None:
            return
        launch_id, record_path = resolve_session_record_override(project_dir, tool)
        write_session_record(data, session_id, source, project_dir, tool, launch_id, record_path)
    except Exception as exc:
        sys.stderr.write(f"[codex-hook] Failed to write project session record: {exc}\n")


def build_hook_output(
    session_id: str, source: str, startup_context: str | None, default_team: str, identity: str, welcome_message: str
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
        "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "\n".join(lines)},
    }


def main(tool: str = "codex") -> int:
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

    write_project_session_record(data, session_id, source, tool)
    write_idle_marker(
        project_dir=project_dir,
        cwd=cwd,
        session_id=session_id,
        team=default_team,
        identity=identity,
        source=source,
        tool=tool,
    )
    startup_context = build_repo_startup_context(project_dir, atm_config, identity, source, data)
    if startup_context is None:
        startup_context = run_project_startup_context(project_dir, source, stderr_prefix="[codex-hook]")
    tmux_pane_warning = build_tmux_pane_warning(
        atm_team=safe_str(os.environ.get("ATM_TEAM")),
        atm_identity=safe_str(os.environ.get("ATM_IDENTITY")),
        tmux_pane=safe_str(os.environ.get("TMUX_PANE")),
    )
    if tmux_pane_warning:
        startup_context = tmux_pane_warning if startup_context is None else f"{startup_context}\n{tmux_pane_warning}"

    try:
        json.dump(
            build_hook_output(session_id, source, startup_context, default_team, identity, welcome_message), sys.stdout
        )
        sys.stdout.write("\n")
    except Exception as exc:
        sys.stderr.write(f"[codex-hook] Failed to emit hook output: {exc}\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
