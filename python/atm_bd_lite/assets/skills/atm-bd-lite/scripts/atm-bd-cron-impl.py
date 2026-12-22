"""Lite dispatcher: close completed parents and assign ready named beads."""
# REQ-ABD-0032: the phase's cron holds a ready bead that fails the dispatch gate

import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from atm_bd import cron_collect
from atm_bd.atm import json_call
from atm_bd.collectors import bd
from atm_bd.cron_collect import assign_actions, close_parents
from atm_bd.cron_errors import CronFailure
from atm_bd.nag import nag_closed_tasks
from atm_bd.phase import _raw
from atm_bd.ready import ready_ids

CRON_TICK_SECONDS = 28
ROOT = Path(__file__).resolve().parent.parent


def run(envelope):
    if envelope.get("hook") == "cron.stop":
        return {"stop": False}
    start = time.monotonic()
    deadline = start + CRON_TICK_SECONDS
    repo = (
        Path.cwd()
    )  # ADR-ABD-0001: route_hook runs cron in the owner's primary checkout
    try:
        config = _raw(repo / ".atm-bd" / f"phase-{envelope['phase']}.toml")
        root = config.get("root") if isinstance(config, dict) else None
        if not isinstance(root, str) or not root:
            return {
                "result": "pass-through",
                "cron-output": [
                    {"kind": "error", "body": "Set root in the phase file, then retry"}
                ],
            }
        result = bd.collect(
            envelope["phase"], root, repo, deadline=deadline, list_only=True
        )
        rows = result.data["rows"]
        skips = (
            [{"kind": "error", "body": f"{result.failure.error}. {result.failure.fix}"}]
            if result.failure
            else []
        )
        if rows is None:
            return {"result": "pass-through", "cron-output": skips}
        _, close_skips = close_parents(rows, ROOT, deadline=deadline)
        skips.extend(close_skips)
        # REQ-ABD-0092: readiness from ready.py
        ready = ready_ids(rows, datetime.now(UTC))
        beads = [
            r
            for r in rows
            if r["id"] in ready and "anchor" not in (r.get("labels") or [])
        ]

        team = envelope["team"]
        tasks = json_call(
            ["task", "list", "--all", "--team", team, "--json"], team, deadline
        )
        opened = [
            t for t in tasks if t.get("state", "").lower() in ("assigned", "active")
        ]
        lead = config.get("phase-lead") if isinstance(config, dict) else None

        def run_atm(args, identity=None, team=None):
            return json_call(args, team, deadline, identity=identity)

        skips.extend(nag_closed_tasks(opened, rows, lead, team, runner=run_atm))
        worktrees = cron_collect.worktrees_by_branch(repo, deadline)

        def extra_values(bead):
            path = worktrees.get((bead.get("metadata") or {}).get("branch"))
            return {
                "templates": ".atm-bd/atm-bd-lite/templates",  # REQ-ABD-0068: relative to the repository root
                "primary": str(repo),
                **({"worktree_path": path} if path else {}),
            }

        actions, dispatch_skips = assign_actions(
            envelope,
            beads,
            repo / ".atm-bd/atm-bd-lite",
            "atm-bd-lite.cron",
            extra_values=extra_values,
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
