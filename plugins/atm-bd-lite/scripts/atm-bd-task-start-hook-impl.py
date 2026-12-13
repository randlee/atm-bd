# /// script
# requires-python = ">=3.11"
# dependencies = ["atm-bd-types==0.4.0"]
# ///
"""task.start and task.assign (diagrams/task-start.d2): the bead's assignee is the agent; no writes."""

TIMEOUT_MS = 2500

import subprocess
import sys
from pathlib import Path

import atm_bd_types as types
from atm_bd.bd import Bd
from atm_bd_types import ErrorId as E
from atm_bd_types import HookReply as Reply
from atm_bd_types import Refusal


def handle(req, cwd, hook, run=subprocess.run):
    rows = Bd(cwd, timeout=1, runner=run).show([req.task_id])
    bead = rows[0] if rows else {}
    name = (bead.get("metadata") or {}).get("phase")
    if name != req.phase or not (cwd / ".atm-bd" / f"phase-{name}.toml").is_file():
        return Reply.not_applicable()
    if not any(label.startswith("stage:") for label in bead.get("labels") or []):
        return Reply.not_applicable()
    target = req.assignee if hook == types.Hook.TASK_ASSIGN else req.caller
    if not target or bead.get("assignee") != target:
        return Refusal(
            E.TASK_NOT_ASSIGNEE,
            bead=req.task_id,
            agent=bead.get("assignee") or "unassigned",
        )
    return Reply.pass_through()


def run(stdin=None, cwd=None, runner=subprocess.run, hook=types.Hook.TASK_START):
    stdin = sys.stdin.read() if stdin is None else stdin
    try:
        req = types.HookRequest.parse(stdin)
        reply = (
            req
            if isinstance(req, Refusal)
            else handle(req, (cwd or Path.cwd()).resolve(), hook, runner)
        )
    except Exception as error:  # noqa: BLE001 - a hook replies with a refusal, never crashes
        reply = Refusal(E.CACHE_UNAVAILABLE, phase="", reason=str(error))
    return (Reply.refused(reply) if isinstance(reply, Refusal) else reply).to_json(hook)


if __name__ == "__main__":
    print(run())
