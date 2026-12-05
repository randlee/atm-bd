"""Install user-level session hooks without touching project or legacy scripts."""

from __future__ import annotations

import difflib
import json
import shlex
import shutil
from pathlib import Path
from typing import Any

SPECS = (
    ("claude", ".claude/settings.json", "SessionStart"),
    ("codex", ".codex/hooks.json", "SessionStart"),
    ("cursor", ".cursor/hooks.json", "sessionStart"),
)


def _owned(command: object, harness: str) -> bool:
    if not isinstance(command, str):
        return False
    try:
        words = shlex.split(command)
    except ValueError:
        return False
    legacy = f"/.{harness}/scripts/session-start.py"
    if harness in {"claude", "codex"} and any(word.endswith(legacy) for word in words):
        return True
    return (
        len(words) == 4
        and Path(words[0]).name == "atm-bd"
        and words[1:]
        == [
            "session-start",
            "--harness",
            harness,
        ]
    )


def _rewrite(document: dict[str, Any], harness: str, event: str) -> dict[str, Any]:
    hooks = document.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise TypeError("hooks must be an object")
    entries = hooks.get(event, [])
    if not isinstance(entries, list):
        raise TypeError(f"hooks.{event} must be an array")
    result = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise TypeError(f"hooks.{event} contains a non-object entry")
        nested = entry.get("hooks")
        if isinstance(nested, list):
            kept = [hook for hook in nested if not (isinstance(hook, dict) and _owned(hook.get("command"), harness))]
            if kept or kept == nested:
                result.append({**entry, "hooks": kept})
        elif not _owned(entry.get("command"), harness):
            result.append(entry)
    command = f"atm-bd session-start --harness {harness}"
    if harness == "cursor":
        result.append({"command": command})
        document.setdefault("version", 1)
    else:
        entry: dict[str, Any] = {"hooks": [{"type": "command", "command": command}]}
        if harness == "claude":
            entry["matcher"] = ""
        result.append(entry)
    hooks[event] = result
    return document


def _backup(path: Path) -> Path:
    target = path.with_name(path.name + ".bak")
    index = 1
    while target.exists():
        target = path.with_name(path.name + f".bak.{index}")
        index += 1
    shutil.copy2(path, target)
    return target


def install(home: Path, *, dry_run: bool = False) -> None:
    changes = []
    for harness, relative, event in SPECS:
        path = home / relative
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        document = json.loads(old) if old.strip() else {}
        if not isinstance(document, dict):
            raise TypeError(f"{path} must contain a JSON object")
        new = json.dumps(_rewrite(document, harness, event), indent=2, ensure_ascii=False) + "\n"
        if old != new:
            changes.append((path, old, new))
    for path, old, new in changes:
        if dry_run:
            print(
                "".join(
                    difflib.unified_diff(
                        old.splitlines(True), new.splitlines(True), fromfile=str(path), tofile=str(path)
                    )
                ),
                end="",
            )
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            print(f"Backup: {_backup(path)}")
        path.write_text(new, encoding="utf-8")
        print(f"Updated: {path}")
    print(
        "Codex: if disabled, enable features.hooks in ~/.codex/config.toml; restart Codex, open /hooks, and review and trust the new SessionStart hook."
    )
    print("Cursor sessionStart runs on startup; Cursor has no post-compaction event.")
