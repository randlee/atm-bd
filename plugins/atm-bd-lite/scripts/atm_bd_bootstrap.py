"""Standard-library entry point shared by ATM's Lite hooks and cron."""

from __future__ import annotations

import json
import os
import sys
import tomllib
from pathlib import Path


def ensure_atm_bd(*, hook: bool) -> bool:
    """Use the installed atm-bd interpreter or safely decline this invocation."""
    record = Path.cwd() / ".atm-bd" / "installed.toml"
    try:
        with record.open("rb") as source:
            installed = tomllib.load(source).get("atm-bd", {})
    except (OSError, tomllib.TOMLDecodeError) as error:
        _unavailable(f"cannot read {record}: {error}", hook=hook)
        return False
    interpreter = installed.get("python") if isinstance(installed, dict) else None
    if not isinstance(interpreter, str) or not Path(interpreter).is_absolute():
        _unavailable(f"{record} has no absolute [atm-bd] python interpreter", hook=hook)
        return False
    if not os.path.isfile(interpreter) or not os.access(interpreter, os.X_OK):
        _unavailable(f"recorded interpreter is unavailable: {interpreter}", hook=hook)
        return False
    if Path(sys.executable).absolute() == Path(interpreter).absolute():
        return True
    try:
        os.execv(interpreter, [interpreter, str(Path(__file__).with_name(_entry_name())), *sys.argv[1:]])
    except OSError as error:
        _unavailable(f"cannot run recorded interpreter {interpreter}: {error}", hook=hook)
        return False


def _entry_name() -> str:
    return Path(sys.argv[0]).name


def _unavailable(reason: str, *, hook: bool) -> None:
    print(
        "PHASE_CONFIG_INVALID: "
        f"{reason}; remedy: run atm-bd install from the environment that has atm-bd.",
        file=sys.stderr,
    )
    if hook:
        print(json.dumps({"result": "not-applicable"}, separators=(",", ":")))
        return
    raise SystemExit(1)
