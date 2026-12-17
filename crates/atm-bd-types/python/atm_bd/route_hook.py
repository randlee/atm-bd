#!/usr/bin/env python3
"""ATM's single launcher for profile routes and cron modules."""

import contextlib
import io
import json
import re
import runpy
import subprocess
import sys
from pathlib import Path


def worker(raw, module=None):
    if module is None and json.loads(raw).get("hook", "").startswith("cron."):
        module = next(iter(json.loads(raw).get("request", {}).get("args", [])), None)
    from atm_bd.hook_protocol import answer_doctor

    if (doctor := answer_doctor(raw)) is not None:
        return json.dumps(doctor)
    if module and module != json.loads(raw).get("hook") and json.loads(raw).get("hook", "").startswith("cron."):
        sys.stdin = io.StringIO(raw)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            runpy.run_path(module, run_name="__main__")
        reply = json.loads(out.getvalue())
        if not isinstance(reply, dict) or (
            not isinstance(reply.get("stop"), bool)
            if json.loads(raw).get("hook") == "cron.stop"
            else reply.get("result") not in ("pass-through", "not-applicable", "handled", "refused")
        ):
            raise ValueError("cron returned an invalid reply")
        return json.dumps(reply)
    from atm_bd_types import HookReply, HookRequest, Refusal

    from atm_bd.routes import route

    request = HookRequest.parse(raw)
    reply = request if isinstance(request, Refusal) else route(request, json.loads(raw)["hook"], Path.cwd())
    if isinstance(reply, Refusal):
        reply = HookReply.refused(reply)
    if not isinstance(reply, HookReply):
        raise TypeError("handler must return HookReply or Refusal")
    return reply.to_json(None)


def main():
    raw = sys.stdin.read()
    try:
        if sys.argv[1:2] != ["--worker"]:
            envelope = json.loads(raw)
            phase = envelope.get("phase", "")
            text = (Path.cwd() / ".atm-bd" / ("phase-" + phase + ".toml")).read_text()
            plugin = re.search(r"(?ms)^\[plugin\]\s*$(.*?)(?=^\[|\Z)", text)
            found = re.search(r'^profile\s*=\s*["\']([^"\']+)', plugin.group(1), re.MULTILINE) if plugin else None
            if not found:
                raise ValueError("phase file needs a plugin profile")
            profile = found.group(1)
            helper = Path.cwd() / ".claude/skills/atm-beads/scripts/profile-python.py"
            python = str(runpy.run_path(str(helper))["selected"](Path.cwd(), profile))
            result = subprocess.run(
                [python, str(Path(__file__).resolve()), "--worker", *sys.argv[1:]],
                input=raw,
                capture_output=True,
                text=True,
                check=True,
            )
            print(result.stdout.strip())
            return
        hook = json.loads(raw).get("hook")
        args = sys.argv[2:]
        module = next((arg for arg in args if arg != hook), None)
        print(worker(raw, module))
    except BaseException as error:  # noqa: BLE001 - hooks must always return a protocol reply
        message = f"PHASE_CONFIG_INVALID: {type(error).__name__}: {error}. Run atm-bd install for the phase profile and retry."
        try:
            kind = json.loads(raw).get("hook")
        except (ValueError, TypeError):
            kind = None
        if kind == "doctor":
            reply = {"success": False, "message": message, "findings": []}
        elif kind == "cron.stop":
            reply = {"stop": False, "cron-output": [{"kind": "error", "body": message}]}
        else:
            reply = {"result": "refused", "message": message}
        print(json.dumps(reply))


if __name__ == "__main__":
    main()
