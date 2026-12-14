"""Python 3.8-compatible stdlib launcher shared by ATM's Lite entry points."""

import contextlib
import io
import json
import os
import re
import runpy
import sys
from pathlib import Path

from atm_bd_refusal import refuse as _refuse
from atm_bd_refusal import request_kind as _kind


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
        if kind == "doctor":
            from atm_bd.hook_protocol import answer_doctor

            reply = answer_doctor(raw_input)
            if reply is not None:
                print(json.dumps(reply))
                return
        expected = _version()
        import atm_bd_lite

        script = (
            Path(atm_bd_lite.__file__).parent
            / "assets/skills/atm-bd-lite/scripts"
            / entry
        )
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            runpy.run_path(str(script), run_name="__main__")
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
        _refuse(f"{type(error).__name__}: {error}", expected, kind)


def selected_python():
    helper = Path.cwd() / ".claude/skills/atm-beads/scripts/profile-python.py"
    return str(runpy.run_path(str(helper))["selected"](Path.cwd(), "atm-bd-lite"))


def launch(entry):
    try:
        interpreter = selected_python()
        os.execv(
            interpreter, [interpreter, str(Path(__file__).resolve()), "--worker", entry]
        )
    except BaseException as error:  # noqa: BLE001 - entry failures must return a reply
        try:
            expected = _version()
        except Exception:  # noqa: BLE001 - the manifest may itself be broken
            expected = "unknown"
        _refuse(str(error), expected, _kind())


if __name__ == "__main__":
    if sys.argv[1:] == ["--python"]:
        print(selected_python())
    else:
        _worker(sys.argv[2])
