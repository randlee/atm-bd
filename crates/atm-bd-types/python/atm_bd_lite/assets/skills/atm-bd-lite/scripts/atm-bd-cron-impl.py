"""Lite dispatcher: close completed parents and assign ready named beads."""

import json
import sys
import time
from pathlib import Path

from atm_bd.bd import Bd
from atm_bd.cron_collect import _atm, assign_actions, close_parents
from atm_bd.cron_errors import CronFailure
from atm_bd.nag import nag_closed_tasks
from atm_bd.phase import _raw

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

        team = envelope["team"]
        tasks = _atm(["task", "list", "--all", "--team", team, "--json"], deadline)
        opened = [
            t for t in tasks if t.get("state", "").lower() in ("assigned", "active")
        ]
        ids = sorted({t.get("bead_id") or t["task_id"] for t in opened})
        closed = Bd(Path.cwd(), deadline=deadline).ids(ids) if ids else []
        config = _raw(Path.cwd() / ".atm-bd" / f"phase-{envelope['phase']}.toml")
        lead = config.get("phase-lead") if isinstance(config, dict) else None

        def run_atm(args, **context):
            return _atm(args, deadline, **context)

        skips = nag_closed_tasks(opened, closed, lead, team, runner=run_atm)
        actions, dispatch_skips = assign_actions(
            envelope,
            beads,
            Path.cwd() / ".atm-bd/atm-bd-lite",
            "atm-bd-lite.cron",
            extra_values=lambda _bead: {"templates": ".atm-bd/atm-bd-lite/templates"},
            deadline=deadline,
            tasks=tasks,
        )
        skips.extend(dispatch_skips)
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
