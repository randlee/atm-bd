#!/usr/bin/env python3
"""Python 3.8-compatible ATM launcher for the Lite implementation."""

import json
import sys
from pathlib import Path
from runpy import run_path

TIMEOUT_MS = 2500

if __name__ == "__main__":
    try:
        launch = run_path(str(Path(__file__).with_name("atm_bd_bootstrap.py")))[
            "launch"
        ]
        launch("atm-bd-task-assign-hook-impl.py", hook=True)
    except BaseException as error:  # noqa: BLE001 - a missing bootstrap must refuse
        message = f"PHASE_CONFIG_INVALID: {type(error).__name__}: {error}. Run `atm-bd install atm-bd-lite` from the profile environment."
        try:
            request = json.loads(sys.stdin.read())
            kind = request.get("hook") if isinstance(request, dict) else None
        except (ValueError, TypeError):
            kind = None
        reply = {"result": "refused", "message": message}
        if kind == "cron.stop":
            reply = {"stop": False, "cron-output": [{"kind": "error", "body": message}]}
        elif kind == "doctor":
            reply = {"success": False, "message": message, "findings": []}
        print(message, file=sys.stderr)
        print(json.dumps(reply))
