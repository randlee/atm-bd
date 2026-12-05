#!/usr/bin/env python3
"""Global SessionStart hook for Claude Code."""

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, "/Users/randlee/.scripts")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from atm_hook_lib import atm_home, first_str  # noqa: E402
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


def load_team_lead_context(team: str) -> tuple[str, str]:
    if not team:
        return "", ""
    try:
        cfg_path = atm_home() / ".claude" / "teams" / team / "config.json"
        cfg = json.loads(cfg_path.read_text())
        lead_agent_id = str(cfg.get("leadAgentId", "") or "")
        lead_session_id = str(cfg.get("leadSessionId", "") or "")
        lead_name = lead_agent_id.split("@", 1)[0].strip() if lead_agent_id else ""
        return lead_name, lead_session_id.strip()
    except Exception:
        return "", ""


def emit_claude_startup_context(lines: list[str]) -> None:
    text = "\n".join(line for line in lines if line)
    if not text:
        return
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "SessionStart",
                    "additionalContext": text,
                }
            }
        )
    )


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
        allowed_root = (project_dir / ".sc" / "sessions" / "claude").resolve()
        record_path.relative_to(allowed_root)
        if record_path.suffix != ".json":
            raise ValueError("SC_SESSION_RECORD must end in .json")
        return launch_id, record_path
    except Exception as exc:
        sys.stderr.write(f"[atm-hook] Ignoring invalid session record override: {exc}\n")
        return None, None


def find_existing_session_record(sessions_dir: Path, session_id: str) -> Path | None:
    try:
        matches = sorted(sessions_dir.glob(f"*-{session_id}.json"))
    except Exception:
        return None
    return matches[0] if matches else None


def resolve_project_dir(data: dict[str, Any]) -> tuple[Path | None, Path | None]:
    """Resolve the project root the same way the Codex hook does: scan for
    `.atm.toml` by walking up from cwd to the git toplevel. Falls back to
    `CLAUDE_PROJECT_DIR` when cwd-based resolution yields nothing."""
    cwd = safe_str(data.get("cwd"))
    project_dir, toml_path = find_atm_toml(cwd)
    if project_dir is not None:
        return project_dir, toml_path
    raw = os.environ.get("CLAUDE_PROJECT_DIR", "").strip()
    if not raw:
        return None, None
    project_dir = Path(raw).expanduser().resolve()
    toml_path = project_dir / ".atm.toml"
    if not toml_path.is_file():
        toml_path = None
    return project_dir, toml_path


def write_mru_record(
    cwd: str | None,
    session_id: str,
    source: str,
    identity: str,
    lead_name: str,
    atm_active: bool,
    default_team: str,
) -> None:
    if source not in {"startup", "resume", "clear"} or not cwd:
        return
    try:
        mru_dir = Path.home() / ".claude" / "mru"
        mru_dir.mkdir(parents=True, exist_ok=True)
        folder_name = Path(cwd).name or "root"
        is_lead = (not atm_active) or (bool(identity) and bool(lead_name) and identity == lead_name)
        lines = [f"path: {cwd}"]
        if is_lead and session_id:
            lines.append(f"session_id: {session_id}")
        if default_team:
            lines.append(f"atm_team: {default_team}")
        if identity:
            lines.append(f"atm_identity: {identity}")
        lines.append(f"source: {source}")
        lines.append(f"updated: {iso_now()}")
        (mru_dir / folder_name).write_text("\n".join(lines) + "\n")
    except Exception as exc:
        sys.stderr.write(f"[atm-hook] Failed to write MRU record: {exc}\n")


def write_project_session_record(data: dict[str, Any], session_id: str, source: str) -> None:
    if source not in SESSION_SOURCES_CREATE_RECORD or not session_id:
        return
    project_dir, _toml_path = resolve_project_dir(data)
    if project_dir is None:
        return
    try:
        sessions_dir = project_dir / ".sc" / "sessions" / "claude"
        sessions_dir.mkdir(parents=True, exist_ok=True)
        launch_id_override, record_path_override = resolve_session_record_override(project_dir)

        now = iso_now()
        cwd = safe_str(data.get("cwd"))
        transcript_path = safe_str(data.get("transcript_path"))
        agent_id = safe_str(data.get("agent_id"))
        agent_type = safe_str(data.get("agent_type"))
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
        launch_id = launch_id_override or safe_str(existing_data.get("launch_id")) or f"claude-{session_id}"
        record_path = existing_path or (sessions_dir / f"{timestamp_prefix(started_at)}-{session_id}.json")

        record = {
            "launch_id": launch_id,
            "tool": "claude",
            "native_session_id": session_id,
            "project_dir": str(project_dir),
            "cwd": cwd,
            "transcript_path": transcript_path,
            "source": source,
            "launcher": "global-claude-session-start-hook",
            "mode": "interactive",
            "status": existing_data.get("status") or "started",
            "started_at": started_at,
            "updated_at": now,
        }
        if agent_id is not None:
            record["agent_id"] = agent_id
        elif existing_data.get("agent_id"):
            record["agent_id"] = existing_data["agent_id"]
        if agent_type is not None:
            record["agent_type"] = agent_type
        elif existing_data.get("agent_type"):
            record["agent_type"] = existing_data["agent_type"]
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
        sys.stderr.write(f"[atm-hook] Failed to write project session record: {exc}\n")


def main() -> int:
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict):
            data = {}
    except Exception:
        data = {}

    session_id: str = data.get("session_id", "") or ""
    source: str = data.get("source", "init") or "init"
    write_project_session_record(data, session_id, source)
    project_dir, toml_path = resolve_project_dir(data)

    atm_config = read_repo_atm_toml(toml_path)
    core: dict[str, Any] = {}
    if isinstance(atm_config, dict):
        maybe_core = atm_config.get("atm")
        if isinstance(maybe_core, dict):
            core = maybe_core
    default_team: str = first_str(os.environ.get("ATM_TEAM"), core.get("default_team")) or ""
    identity: str = first_str(os.environ.get("ATM_IDENTITY"), core.get("identity")) or ""
    welcome_message: str = core.get("welcome-message", "") or ""

    context_lines: list[str] = []
    if session_id:
        if source == "compact":
            context_lines.append(f"SESSION_ID={session_id} (returning from compact)")
        elif source == "resume":
            context_lines.append(f"SESSION_ID={session_id} (resumed session)")
        else:
            context_lines.append(f"SESSION_ID={session_id} (starting fresh)")

    if atm_config is None and not default_team and not identity:
        emit_claude_startup_context(context_lines)
        return 0

    if isinstance(atm_config, dict):
        toml_team: str = (
            core.get("default_team", "")
            if isinstance(core.get("default_team", ""), str)
            else ""
        )
        env_team = (os.environ.get("ATM_TEAM") or "").strip()
        if env_team and toml_team and env_team != toml_team:
            sys.stderr.write(
                f"[atm-hook] WARNING: ATM_TEAM='{env_team}' overrides .atm.toml default_team='{toml_team}'\n"
            )

    if default_team:
        context_lines.append(f"ATM team: {default_team}")
    if identity:
        context_lines.append(f"ATM identity: {identity}")
    if welcome_message:
        context_lines.append(f"Welcome: {welcome_message}")

    startup_context = build_repo_startup_context(project_dir, atm_config, identity, source, data)
    if startup_context is None:
        startup_context = run_project_startup_context(
            project_dir,
            source,
            stderr_prefix="[atm-hook]",
        )
    tmux_warning = build_tmux_pane_warning(
        atm_team=safe_str(os.environ.get("ATM_TEAM")),
        atm_identity=safe_str(os.environ.get("ATM_IDENTITY")),
        tmux_pane=safe_str(os.environ.get("TMUX_PANE")),
    )
    if tmux_warning:
        startup_context = tmux_warning if startup_context is None else f"{startup_context}\n{tmux_warning}"
    if startup_context:
        context_lines.append("")
        context_lines.append(startup_context)

    lead_name, lead_session_id = load_team_lead_context(default_team)
    cwd = safe_str(data.get("cwd")) or (str(project_dir) if project_dir is not None else "") or os.getcwd()
    atm_active = atm_config is not None or bool(default_team) or bool(identity)
    write_mru_record(cwd, session_id, source, identity, lead_name, atm_active, default_team)

    lead_session_collision = (
        bool(session_id)
        and bool(default_team)
        and bool(identity)
        and bool(lead_name)
        and bool(lead_session_id)
        and session_id == lead_session_id
        and identity != lead_name
    )
    if lead_session_collision:
        sys.stderr.write(
            f"[atm-hook] WARNING: refusing session_start relay for non-lead identity "
            f"'{identity}' using reserved leadSessionId '{session_id}' (lead='{lead_name}')\n"
        )
        emit_claude_startup_context(context_lines)
        return 0

    if session_id and default_team and identity:
        try:
            sessions_dir = atm_home() / ".claude" / "teams" / default_team / "sessions"
            sessions_dir.mkdir(parents=True, exist_ok=True)
            session_file = sessions_dir / f"{session_id}.json"
            existing_created_at: float | None = None
            if session_file.exists():
                try:
                    existing = json.loads(session_file.read_text())
                    if existing.get("session_id") == session_id:
                        existing_created_at = existing.get("created_at")
                except Exception:
                    pass
            now = time.time()
            session_data = {
                "session_id": session_id,
                "team": default_team,
                "identity": identity,
                "pid": os.getppid(),
                "created_at": existing_created_at if existing_created_at else now,
                "updated_at": now,
            }
            session_file.write_text(json.dumps(session_data))
        except Exception as exc:
            sys.stderr.write(f"[atm-hook] Failed to write session file: {exc}\n")

    emit_claude_startup_context(context_lines)
    return 0


if __name__ == "__main__":
    sys.exit(main())
