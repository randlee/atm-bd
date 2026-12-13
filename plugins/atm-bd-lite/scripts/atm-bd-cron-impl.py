"""Lite dispatcher: close completed parents and assign ready named beads."""

import json
import sys
import time
from pathlib import Path

from atm_bd.bd import Bd
from atm_bd.cron_collect import assign_actions, close_parents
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
        beads = Bd(Path.cwd(), deadline=deadline).ready(envelope["phase"])

        actions, skips = assign_actions(
            envelope,
            beads,
            Path.cwd() / ".atm-bd" / "atm-bd-lite",
            "atm-bd-lite.cron",
            deadline=deadline,
        )
        reply = (
            {"result": "handled", "atm-action": actions}
            if actions
            else {"result": "pass-through"}
        )
        if skips:
            reply["cron-output"] = skips[:32]
        return reply
    except CronFailure as error:
        return {"result": "refused", "message": error.message()}


if __name__ == "__main__":
    print(json.dumps(run(json.loads(sys.stdin.read()))))
