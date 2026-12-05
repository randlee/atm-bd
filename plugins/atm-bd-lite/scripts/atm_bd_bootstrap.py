"""Python 3.8-compatible stdlib launcher shared by ATM's Lite entry points."""

import json
import os
import sys
from pathlib import Path


def launch(entry, hook):
    interpreter_file = Path.cwd() / ".atm-bd" / "python"
    try:
        interpreter = interpreter_file.read_text(encoding="utf-8").strip()
    except OSError as error:
        _unavailable(f"cannot read {interpreter_file}: {error}", hook)
        return
    if not interpreter or not Path(interpreter).is_absolute():
        _unavailable(f"{interpreter_file} has no absolute Python interpreter", hook)
        return
    if not os.path.isfile(interpreter) or not os.access(interpreter, os.X_OK):
        _unavailable(f"recorded interpreter is unavailable: {interpreter}", hook)
        return
    script = Path(__file__).with_name(entry)
    if not script.is_file():
        _unavailable(f"registered implementation is unavailable: {script}", hook)
        return
    try:
        os.execv(interpreter, [interpreter, str(script), *sys.argv[1:]])
    except OSError as error:
        _unavailable(f"cannot run recorded interpreter {interpreter}: {error}", hook)


def _unavailable(reason, hook):
    print(
        f"PHASE_CONFIG_INVALID: {reason}; remedy: run `atm-bd install` from the environment that has atm-bd.",
        file=sys.stderr,
    )
    if hook:
        print('{"result":"not-applicable"}')
    else:
        raise SystemExit(1)
