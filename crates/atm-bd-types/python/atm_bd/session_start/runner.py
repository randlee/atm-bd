"""Run the existing session hook and append phase directive pointers."""
# ADR-ABD-0001: atm-bd uses its primary checkout

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tomllib
from pathlib import Path
from typing import Any

from .. import instructions
from . import claude, codex
from .session_start_shared import find_atm_toml


def _pointers(harness: str, data: dict[str, Any], output: dict[str, Any]) -> list[str]:
    cwd = data.get("cwd")
    repo = (
        find_atm_toml(cwd if isinstance(cwd, str) and cwd else os.getcwd())[0] or Path.cwd()
    )  # ADR-ABD-0001: primary checkout
    context = output.get("hookSpecificOutput", {}).get("additionalContext", "")
    identity = next((line[14:] for line in context.splitlines() if line.startswith("ATM identity: ")), None)
    try:
        return instructions.resolve(repo, harness, identity or os.environ.get("ATM_IDENTITY"))
    except (instructions.InstructionsFailure, OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return []


def _insert_pointers(context: str, pointers: list[str]) -> str:
    lines = context.splitlines()
    index = 0
    while index < len(lines) and lines[index].startswith(("SESSION_ID", "ATM team:", "ATM identity:")):
        index += 1
    lines[index:index] = pointers
    return "\n".join(lines)


def _run(harness: str, data: dict[str, Any]) -> dict[str, Any]:
    """Preserve the original hook's side effects and adapt its emitted JSON."""
    stream = io.StringIO()
    previous = sys.stdin
    try:
        sys.stdin = io.StringIO(json.dumps(data))
        with contextlib.redirect_stdout(stream):
            claude.main() if harness == "claude" else codex.main(tool=harness)
    finally:
        sys.stdin = previous
    raw = stream.getvalue().strip()
    output = json.loads(raw) if raw else {"hookSpecificOutput": {"additionalContext": ""}}
    inner = output.setdefault("hookSpecificOutput", {})
    context = _insert_pointers(inner.get("additionalContext", ""), _pointers(harness, data, output))
    if harness == "cursor":
        return {"additional_context": context}
    inner["hookEventName"] = "SessionStart"
    inner["additionalContext"] = context
    return output


def _fallback(harness: str, data: dict[str, Any]) -> dict[str, Any]:
    session = data.get("session_id")
    lines = [f"SESSION_ID={session}" if isinstance(session, str) and session else "SESSION_ID unavailable"]
    team = os.environ.get("ATM_TEAM", "")
    identity = os.environ.get("ATM_IDENTITY", "")
    try:
        cwd = data.get("cwd")
        if isinstance(cwd, str) and cwd:
            config = tomllib.loads((Path(cwd) / ".atm.toml").read_text())
            section = config.get("atm", {})
            if isinstance(section, dict):
                team = team or section.get("default_team", "")
                identity = identity or section.get("identity", "")
    except (OSError, ValueError):
        pass
    if isinstance(team, str) and team:
        lines.append(f"ATM team: {team}")
    if isinstance(identity, str) and identity:
        lines.append(f"ATM identity: {identity}")
    lines.append("WARNING: session-start failed; some startup context may be missing.")
    text = "\n".join(lines)
    if harness == "cursor":
        return {"additional_context": text}
    return {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}


def run(harness: str, data: dict[str, Any]) -> dict[str, Any]:
    """Always return a valid hook response, even if session bookkeeping fails."""
    data = dict(data)
    if harness == "cursor" and not data.get("cwd"):
        roots = data.get("workspace_roots")
        if isinstance(roots, list) and roots and isinstance(roots[0], str) and roots[0]:
            data["cwd"] = roots[0]
    try:
        return _run(harness, data)
    except Exception:  # noqa: BLE001 - SessionStart must never block a session.
        return _fallback(harness, data)
