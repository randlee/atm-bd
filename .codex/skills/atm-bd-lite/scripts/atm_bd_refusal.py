"""Small stdlib-only refusal reply shared by Lite launchers."""

import json
import sys
from pathlib import Path


def refuse(reason, version="unknown", kind=None, code="PHASE_CONFIG_INVALID"):
    remedy = f"Run `atm-bd install atm-bd-lite --repo {Path.cwd()}` from an environment with atm-bd {version}."
    message = f"{code}: {reason}. {remedy}"
    print(message, file=sys.stderr)
    reply = {"result": "refused", "message": message}
    if kind == "cron.stop":
        reply = {"stop": False, "cron-output": [{"kind": "error", "body": message}]}
    elif kind == "doctor":
        reply = {"success": False, "message": message, "findings": []}
    print(json.dumps(reply))


def request_kind(raw=None):
    try:
        value = json.loads(sys.stdin.read() if raw is None else raw)
        return value.get("hook") if isinstance(value, dict) else None
    except (ValueError, TypeError):
        return None
