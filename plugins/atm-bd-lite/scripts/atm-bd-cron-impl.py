"""Lite dispatcher: close completed parents and assign ready named beads."""

import json
import sys
import time
from pathlib import Path

from atm_bd.cron_collect import assign_actions, close_parents, run_bd
from atm_bd.cron_errors import CronFailure

CRON_TICK_SECONDS = 28
ROOT = Path(__file__).resolve().parent.parent


def run(envelope):
    if envelope.get("hook") == "cron.stop":
        return {"stop": False}
    start = time.monotonic()
    deadline = start + CRON_TICK_SECONDS
    try:
        close_parents(envelope["phase"], ROOT, deadline=deadline)
        phase = f"phase-{envelope['phase']}"
        ready_command = [
            "ready",
            "-l",
            phase,
            "--exclude-label",
            "anchor",
            "-n",
            "0",
            "--json",
        ]
        beads = run_bd(ready_command, envelope["phase"], deadline)

        actions, skips = assign_actions(
            envelope, beads, ROOT, "atm-bd-lite.cron", deadline=deadline
        )
        reply = (
            {"result": "handled", "atm-action": actions}
            if actions or skips
            else {"result": "pass-through"}
        )
        if skips:
            reply["cron-output"] = skips[:32]
        return reply
    except CronFailure as error:
        return {"result": "refused", "message": error.message()}


if __name__ == "__main__":
    print(json.dumps(run(json.loads(sys.stdin.read()))))
