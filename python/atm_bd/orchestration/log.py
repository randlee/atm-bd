"""Copied from atm-bd-orchestration atm_bd_console/log.py @9ab8be433: only error_message."""
from __future__ import annotations

from collections.abc import Mapping


def error_message(error: Mapping[str, object]) -> str:
    """Compose one useful, single-line message from a structured boundary error."""
    kind = str(error.get("kind", "error"))
    fix = " ".join(str(error.get("fix", "")).split())
    prefix = f"`{fix}` " if fix else ""
    argv_value = error.get("argv", ())
    argv = tuple(str(part) for part in argv_value) if isinstance(argv_value, (list, tuple)) else ()
    if kind == "command_failed":
        command = _command_words(argv)
        stderr_lines = str(error.get("stderr", "")).splitlines()
        detail = next((" ".join(line.split()) for line in stderr_lines if line.strip()), "no stderr")
        command_detail = f"{command} " if command else ""
        return f"{prefix}{command_detail}[{error.get('code', '?')}] {detail}"
    if kind == "timeout":
        command = " ".join(" ".join(part.split()) for part in argv)
        command_detail = f"{command} " if command else ""
        return f"{prefix}{command_detail}timeout after {error.get('seconds', '?')}s"
    if kind == "parse_failed":
        source = " ".join(str(error.get("source", "")).split())
        message = " ".join(str(error.get("message", "")).split())
        detail = f"{source}: {message}" if source and message else source or message
        return f"{prefix}{kind}" + (f" {detail}" if detail else "")
    detail_value = next((error[key] for key in ("message", "what", "path", "key", "source") if error.get(key)), None)
    detail = " ".join(str(detail_value).split()) if detail_value is not None else None
    if kind == "rejected" and error.get("status") is not None:
        detail = f"HTTP {error['status']}" + (f": {detail}" if detail else "")
    return f"{prefix}{kind}" + (f" {detail}" if detail else "")


def _command_words(argv: tuple[str, ...]) -> str:
    words = []
    for part in argv:
        if part.startswith("-"):
            break
        words.append(part)
    return " ".join(" ".join(word.split()) for word in words)


