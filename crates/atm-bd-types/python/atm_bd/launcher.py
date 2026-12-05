"""Python 3.8-compatible stdlib launcher for the shared ATM entry point."""

import json
import os
import sys
from pathlib import Path


def launch(hook=None):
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
    try:
        os.execv(interpreter, [interpreter, "-m", "atm_bd.entry", *sys.argv[1:]])
    except OSError as error:
        _unavailable(f"cannot run recorded interpreter {interpreter}: {error}", hook)


def _unavailable(reason, hook):
    print(
        f"PHASE_CONFIG_INVALID: {reason}; remedy: run `atm-bd install` from the environment that has atm-bd.",
        file=sys.stderr,
    )
    if hook is None:
        try:
            name = json.load(sys.stdin).get("hook")
            hook = not isinstance(name, str) or not name.startswith("cron.")
        except (ValueError, AttributeError):
            hook = True
    if hook:
        print('{"result":"not-applicable"}')
    else:
        raise SystemExit(1)


if __name__ == "__main__":
    launch()
