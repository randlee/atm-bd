"""Install user-level session hooks without touching project or legacy scripts."""

from __future__ import annotations

import difflib
import itertools
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from atm_bd_types import ErrorId, Refusal

SPECS = (
    ("claude", ".claude/settings.json", "SessionStart"),
    ("codex", ".codex/hooks.json", "SessionStart"),
    ("cursor", ".cursor/hooks.json", "sessionStart"),
)
TEMP_DIRS = ("/tmp",)  # and Python's own temp directory
REMEDY = "Run `uv tool install atm-bd`, then `~/.local/bin/atm-bd install-hooks`."


class HookValidationError(ValueError):
    """Typed refusal when the installed hook command cannot be run."""

    def __init__(self, command: list[str], error: Exception) -> None:
        self.refusal = Refusal(ErrorId.REQUEST_INVALID, field="session hook command")
        super().__init__(
            f"{self.refusal.message()} Cannot run {shlex.join(command)}: {error}. "
            "Reinstall atm-bd in this Python environment and retry `atm-bd install-hooks`."
        )


def _owned(command: object, harness: str) -> bool:
    """atm-bd's own session-start entry; every other entry, the global session-start scripts included, is kept."""
    try:
        words, tail = shlex.split(command) if isinstance(command, str) else [], ["session-start", "--harness", harness]
    except ValueError:
        return False
    return (words[1:] == tail and Path(words[0]).name == "atm-bd") or words[1:] == ["-m", "atm_bd", *tail]


def _refuse_interpreter(executable: str) -> None:
    """A hook must not run an interpreter that a temp-dir cleanup or a checkout change can remove."""
    dirs, home = ((here := Path(os.path.realpath(os.path.dirname(executable)))), *here.parents), Path.home().resolve()
    checkout = any((d / ".git").exists() for d in dirs if d != home and d not in home.parents)  # not dotfiles ~/.git
    if checkout or any(Path(os.path.realpath(t)) in dirs for t in (*TEMP_DIRS, tempfile.gettempdir())):
        found, where = Refusal(ErrorId.REQUEST_INVALID, field="session hook interpreter").message(), "a temp directory"
        raise ValueError(f"{found}. {executable} is in {'a git checkout' if checkout else where}. {REMEDY}")


def _command(harness: str) -> list[str]:
    return [os.path.abspath(sys.executable), "-m", "atm_bd", "session-start", "--harness", harness]


def _validate(harness: str, command: list[str]) -> None:
    """Run the exact hook command in an isolated HOME before changing settings."""
    try:
        with tempfile.TemporaryDirectory(prefix="atm-bd-hook-check-") as directory:
            drop = ("ATM_IDENTITY", "ATM_TEAM", "TMUX_PANE", "SC_LAUNCH_ID", "SC_SESSION_RECORD")
            env = {k: v for k, v in os.environ.items() if k not in drop} | {"HOME": directory, "ATM_HOME": directory}
            event = {"session_id": "atm-bd-hook-check", "source": "compact", "cwd": directory}
            result = subprocess.run(
                command,
                input=json.dumps(event),
                text=True,
                capture_output=True,
                cwd=directory,
                env=env,
                timeout=30,
                check=False,
            )
        if result.returncode:
            raise ValueError(f"exit {result.returncode}: {(result.stderr or result.stdout).strip()}")
        output = json.loads(result.stdout)
        context = (
            output.get("additional_context")
            if harness == "cursor"
            else output["hookSpecificOutput"]["additionalContext"]
        )
        if (
            not isinstance(context, str)
            or "SESSION_ID=atm-bd-hook-check" not in context
            or "WARNING: session-start failed" in context
        ):
            raise ValueError("unexpected session-start output")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as error:
        raise HookValidationError(command, error) from error


def _claim(old: str, new: str, path: Path, force: bool) -> str:
    theirs, ours = os.path.abspath(shlex.split(old)[0]), shlex.split(new)[0]
    if not force and Path(theirs).parent != Path(ours).parent and Path(theirs).exists():  # bin dir = this install
        found = Refusal(ErrorId.REQUEST_INVALID, field="session hook interpreter").message()
        raise ValueError(f"{found}. {path} runs {theirs}. Run `atm-bd install-hooks --force` to point it here.")
    return new


def _rewrite(document: dict[str, Any], harness: str, event: str, path: Path, force: bool) -> dict[str, Any]:
    hooks = document.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise TypeError("hooks must be an object")
    entries = hooks.setdefault(event, [])
    if not isinstance(entries, list):
        raise TypeError(f"hooks.{event} must be an array")
    command, found = shlex.join(_command(harness)), False
    for entry in entries:  # replace atm-bd's entry in place; every other entry stays as it is
        if not isinstance(entry, dict):
            raise TypeError(f"hooks.{event} contains a non-object entry")
        nested = entry.get("hooks")
        for hook in nested if isinstance(nested, list) else [entry]:
            if isinstance(hook, dict) and _owned(hook.get("command"), harness):
                hook["command"], found = _claim(hook["command"], command, path, force), True
    if found:
        return document
    matcher = {"matcher": ""} if harness == "claude" else {}
    nested_entry = {"hooks": [{"type": "command", "command": command}], **matcher}
    entries.append({"command": command} if harness == "cursor" else nested_entry)
    if harness == "cursor":
        document.setdefault("version", 1)
    return document


def _backup(path: Path) -> Path:
    names = (path.with_name(path.name + (f".bak.{index}" if index else ".bak")) for index in itertools.count())
    shutil.copy2(path, target := next(name for name in names if not name.exists()))
    return target


def install(home: Path, *, dry_run: bool = False, force: bool = False) -> None:
    _refuse_interpreter(sys.executable)
    changes = []
    for harness, relative, event in SPECS:
        path = home / relative
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        if any(f"/.{name}/scripts/session-start.py" in old for name in ("claude", "codex")):
            print(f"Kept: {path} runs the global session-start script, which is the user's own.")
            continue
        try:
            document = json.loads(old) if old.strip() else {}
        except json.JSONDecodeError as error:
            raise ValueError(f"Invalid JSON in {path}. Fix the JSON in {path}, then rerun atm-bd install.") from error
        if not isinstance(document, dict):
            raise TypeError(f"{path} must contain a JSON object")
        indent = found.group(1) if (found := re.search(r"\n([ \t]+)\S", old)) else 2  # keep the file's own indent
        new = json.dumps(_rewrite(document, harness, event, path, force), indent=indent, ensure_ascii=False) + "\n"
        if old != new:
            changes.append((harness, path, old, new))
    for harness, *_ in [] if dry_run else changes:
        _validate(harness, _command(harness))
    for _, path, old, new in changes:
        diff = difflib.unified_diff(old.splitlines(True), new.splitlines(True), fromfile=str(path), tofile=str(path))
        print("".join(diff), end="")
        if dry_run:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            print(f"Backup: {_backup(path)}")
        path.write_text(new, encoding="utf-8")
        print(f"Updated: {path}")
    print("Codex: enable features.hooks in ~/.codex/config.toml, restart, then trust the SessionStart hook in /hooks.")
    print("Cursor sessionStart runs on startup; Cursor has no post-compaction event.")
