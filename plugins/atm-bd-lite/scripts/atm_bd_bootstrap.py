"""Python 3.8-compatible stdlib launcher shared by ATM's Lite entry points."""

import contextlib
import io
import json
import os
import re
import runpy
import sys
from pathlib import Path


def _refuse(code, reason, version="unknown", kind=None):
    remedy = f"Run `atm-bd install atm-bd-lite --repo {Path.cwd()}` from an environment with atm-bd {version}."
    message = f"{code}: {reason}. {remedy}"
    print(message, file=sys.stderr)
    reply = {"result": "refused", "message": message}
    if kind == "cron.stop":
        reply = {"stop": False, "cron-output": [{"kind": "error", "body": message}]}
    elif kind == "doctor":
        reply = {"success": False, "message": message, "findings": []}
    print(json.dumps(reply))


def _kind(raw):
    try:
        value = json.loads(raw)
        return value.get("hook") if isinstance(value, dict) else None
    except (ValueError, TypeError):
        return None


def _version():
    manifest = Path(__file__).resolve().parent.parent / "SKILL.md"
    text = manifest.read_text(encoding="utf-8")
    match = re.search(r"(?m)^version:\s*['\"]?([^\s'\"]+)", text)
    if not match:
        raise ValueError(f"{manifest} has no version")
    return match.group(1)


def _worker(entry):
    expected = "unknown"
    kind = None
    try:
        raw_input = sys.stdin.read()
        kind = _kind(raw_input)
        sys.stdin = io.StringIO(raw_input)
        expected = _version()
        from importlib.metadata import version

        actual = version("atm-bd")
        if actual != expected:
            _refuse(
                "ATM_BD_VERSION_MISMATCH",
                f"installed scripts {expected} use atm-bd library {actual}",
                expected,
                kind,
            )
            return
        if kind == "doctor":
            from atm_bd.doctor import doctor_reply

            print(json.dumps(doctor_reply(raw_input)))
            return
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            runpy.run_path(str(Path(__file__).with_name(entry)), run_name="__main__")
        raw = output.getvalue().strip()
        reply = json.loads(raw)
        if not isinstance(reply, dict):
            raise TypeError("implementation did not return a JSON object")
        if kind == "cron.stop":
            valid = isinstance(reply.get("stop"), bool)
        else:
            valid = reply.get("result") in (
                "pass-through",
                "not-applicable",
                "handled",
                "refused",
            )
        if not valid:
            raise ValueError("implementation returned an invalid reply")
        if reply.get("result") == "refused":
            print(reply.get("message", "hook refused"), file=sys.stderr)
        print(raw)
    except BaseException as error:  # noqa: BLE001 - entry failures must return a reply
        _refuse(
            "PHASE_CONFIG_INVALID",
            f"{type(error).__name__}: {error}",
            expected,
            kind,
        )


def launch(entry, hook):
    del hook
    interpreter_file = Path.cwd() / ".atm-bd" / "python"
    try:
        interpreter = interpreter_file.read_text(encoding="utf-8").strip()
        if not interpreter or not Path(interpreter).is_absolute():
            raise ValueError(f"{interpreter_file} has no absolute Python interpreter")
        if not os.path.isfile(interpreter) or not os.access(interpreter, os.X_OK):
            raise ValueError(f"recorded interpreter is unavailable: {interpreter}")
        os.execv(
            interpreter, [interpreter, str(Path(__file__).resolve()), "--worker", entry]
        )
    except BaseException as error:  # noqa: BLE001 - entry failures must return a reply
        try:
            expected = _version()
        except Exception:  # noqa: BLE001 - the manifest may itself be broken
            expected = "unknown"
        _refuse("PHASE_CONFIG_INVALID", str(error), expected, _kind(sys.stdin.read()))


if __name__ == "__main__":
    _worker(sys.argv[2])
