"""Run the existing session hook and append phase directive pointers."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
from typing import Any

from .. import instructions
from . import claude, codex
from .session_start_shared import resolve_project_dir


def _pointers(data: dict[str, Any], output: dict[str, Any]) -> list[str]:
    cwd = data.get("cwd")
    repo = resolve_project_dir(cwd) if isinstance(cwd, str) and cwd else Path.cwd()
    if not (repo / ".atm-bd").is_dir():
        return []
    context = output.get("hookSpecificOutput", {}).get("additionalContext", "")
    identity = next((line[14:] for line in context.splitlines() if line.startswith("ATM identity: ")), None)
    try:
        return instructions.resolve(repo, identity or os.environ.get("ATM_IDENTITY"))
    except (instructions.InstructionsFailure, OSError, ValueError):
        return []


def _insert_pointers(context: str, pointers: list[str]) -> str:
    lines = context.splitlines()
    index = 0
    while index < len(lines) and lines[index].startswith(("SESSION_ID", "ATM team:", "ATM identity:")):
        index += 1
    lines[index:index] = pointers
    return "\n".join(lines)


def run(harness: str, data: dict[str, Any]) -> dict[str, Any]:
    """Preserve the original hook's side effects and adapt its emitted JSON."""
    import sys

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
    context = _insert_pointers(inner.get("additionalContext", ""), _pointers(data, output))
    if harness == "cursor":
        return {"additional_context": context}
    inner["hookEventName"] = "SessionStart"
    inner["additionalContext"] = context
    return output
