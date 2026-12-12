# /// script
# requires-python = ">=3.11"
# dependencies = ["atm-bd-types==0.4.0"]
# ///
"""task.close (diagrams/task-close.yaml): route on the task stage."""

TIMEOUT_MS = 2500

import json
import re
import subprocess
import sys
from pathlib import Path

import atm_bd_types as types
from atm_bd_types import ErrorId as E
from atm_bd_types import HookReply as Reply
from atm_bd_types import Refusal

STAGES = (
    "stage:dev",
    "stage:fix",
    "stage:qa",
    "stage:review",
    "stage:triage",
    "stage:audit",
    "stage:land",
)
SHA = re.compile(r"[0-9a-f]{40}")


def read(*args, cwd, run):
    result = run(args, cwd=cwd, capture_output=True, text=True, timeout=1)
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    return json.loads(result.stdout)


def handle(req, envelope, cwd, run=subprocess.run):
    rows = read("bd", "show", req.task_id, "--json", cwd=cwd, run=run)
    bead = rows[0] if rows else {}
    name = (bead.get("metadata") or {}).get("phase")
    if name != req.phase or not (cwd / ".atm-bd" / f"phase-{name}.toml").is_file():
        return Reply.not_applicable()
    stage = next((s for s in STAGES if s in (bead.get("labels") or [])), None)
    if stage is None:
        return Reply.not_applicable()
    actions = [
        types.HookAction.close_original(req),
        types.HookAction.cron_trigger(name),
    ]
    claimed = (
        bead.get("status") in ("in_progress", "hooked")
        and bead.get("assignee") == req.caller
    )
    if envelope["request"]["task_op"]["outcome"] in ("refused", "cancelled"):
        return (
            Refusal(E.BEAD_STILL_CLAIMED, bead=req.task_id)
            if claimed
            else Reply.handled(actions)
        )
    source = envelope["request"]["message_source"].get("Template") or {}
    values = {**source.get("var_file_values", {}), **source.get("explicit_values", {})}
    match stage:
        case "stage:dev" | "stage:fix" | "stage:land":
            if not SHA.fullmatch(str(values.get("head") or values.get("sha") or "")):
                return Refusal(
                    E.FIX_EVIDENCE, cause="head or sha must be a 40-hex commit"
                )
        case (
            "stage:triage" | "stage:audit" | "stage:review"
        ):  # report closes: no evidence to check
            pass
        case (
            "stage:qa"
        ):  # every finding exists; a severity:blocking one blocks the sprint
            ids = values.get("ids", [])
            if not isinstance(ids, list) or any(
                not isinstance(ident, str) or not ident for ident in ids
            ):
                return Refusal(E.FINDINGS_IDS_INVALID)
            sprint = (bead.get("metadata") or {}).get("sprint_bead")
            deps = (
                read("bd", "show", sprint, "--json", cwd=cwd, run=run)[0].get(
                    "dependencies"
                )
                or []
            )
            blockers = {
                d.get("depends_on_id") for d in deps if d.get("type") == "blocks"
            }
            missing = []
            for ident in ids:
                found = read("bd", "show", ident, "--json", cwd=cwd, run=run)
                meta = (found[0].get("metadata") or {}) if found else {}
                if not found or (
                    meta.get("severity") == "blocking" and ident not in blockers
                ):
                    missing.append(ident)
            if missing:
                return Refusal(E.FINDINGS_NOT_POURED, ids=missing, sprint=sprint)
    if (
        stage == "stage:triage"
        and (bead.get("metadata") or {}).get("hold_for_children") is True
        and bead.get("status") == "open"
        and not bead.get("assignee")
    ):
        children = read(
            "bd",
            "list",
            "--parent",
            req.task_id,
            "--all",
            "-n",
            "0",
            "--json",
            cwd=cwd,
            run=run,
        )
        if children:
            return Reply.handled(actions)
    if bead.get("status") != "closed":
        return Refusal(E.BEAD_NOT_CLOSED, bead=req.task_id)
    return Reply.handled(actions)


def run(stdin=None, cwd=None, runner=subprocess.run):
    stdin = sys.stdin.read() if stdin is None else stdin
    try:
        req = types.HookRequest.parse(stdin)
        if isinstance(req, Refusal):
            return Reply.refused(req).to_json(types.Hook.TASK_CLOSE)
        reply = handle(req, json.loads(stdin), (cwd or Path.cwd()).resolve(), runner)
    except Exception as error:  # noqa: BLE001 - a hook replies with a refusal, never crashes
        reply = Refusal(E.CACHE_UNAVAILABLE, phase="", reason=str(error))
    if isinstance(reply, Refusal):
        reply = Reply.refused(reply)
    return reply.to_json(types.Hook.TASK_CLOSE)


if __name__ == "__main__":
    print(run())
