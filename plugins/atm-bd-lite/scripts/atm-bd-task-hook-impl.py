# /// script
# requires-python = ">=3.11"
# dependencies = ["atm-bd-types==0.4.0"]
# ///
TIMEOUT_MS = 2500
BD_SHOW_TIMEOUT_SECONDS = 1.5

import json
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import atm_bd_types as types
from atm_bd.beads import _not_found
from atm_bd.doctor import doctor_reply


# fmt: off
def _under(row: dict, root: str, by_id: dict, run: Callable[..., subprocess.CompletedProcess[str]], started: float, clock: Callable[[], float]) -> bool | None:
    parent, seen = row.get("parent"), set()
    while isinstance(parent, str) and parent not in seen:
        if parent == root: return True
        seen.add(parent)
        ancestor = by_id.get(parent)
        if ancestor is None:
            remaining = TIMEOUT_MS / 1000 - (clock() - started)
            if remaining <= 0: return None
            result = run(["bd", "show", parent, "--json"], timeout=remaining, check=False, capture_output=True, text=True)
            if result.returncode: return None
            rows = json.loads(result.stdout)
            if not rows: return None
            ancestor = rows[0]
        parent = ancestor.get("parent")
    return False


def hook(raw: str, run: Callable[..., subprocess.CompletedProcess[str]], clock: Callable[[], float]) -> types.HookReply | str:
    doctor = doctor_reply(raw)
    if doctor is not None:
        return json.dumps(doctor)
    request = types.HookRequest.parse(raw)
    if isinstance(request, types.Refusal):
        return types.HookReply.refused(request)
    envelope = json.loads(raw)
    task_op = envelope.get("request", {}).get("task_op", {})
    if task_op.get("outcome") != "completed":
        return types.HookReply.pass_through()
    path = Path.cwd().resolve() / ".atm-bd" / f"phase-{request.phase}.toml"
    config = types.load_phase_config(str(path))
    if isinstance(config, types.Refusal) or config.plugin.profile != "atm-bd-lite":
        return types.HookReply.not_applicable()
    root = config.plugin.settings.get("root")
    started = clock()
    try:
        bead = run(["bd", "show", request.task_id, "--json"], timeout=BD_SHOW_TIMEOUT_SECONDS, check=False, capture_output=True, text=True)
        if bead.returncode: return types.HookReply.not_applicable() if _not_found(f"{bead.stderr}\n{bead.stdout}") else types.HookReply.refused(types.Refusal(types.ErrorId.CACHE_UNAVAILABLE, phase=request.phase))
        rows = json.loads(bead.stdout)
        if not rows: return types.HookReply.not_applicable()
        if rows[0].get("status") != "closed": return types.HookReply.refused(types.Refusal(types.ErrorId.BEAD_NOT_CLOSED, bead=request.task_id))
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError): return types.HookReply.refused(types.Refusal(types.ErrorId.CACHE_UNAVAILABLE, phase=request.phase))
    try:
        remaining = TIMEOUT_MS / 1000 - (clock() - started)
        if remaining <= 0: return types.HookReply.pass_through()
        ready = run(["bd", "ready", "--json"], timeout=remaining, check=False, capture_output=True, text=True)
        if ready.returncode or not isinstance(root, str) or not root: return types.HookReply.pass_through()
        candidates = json.loads(ready.stdout)
        by_id = {candidate["id"]: candidate for candidate in candidates if isinstance(candidate, dict) and isinstance(candidate.get("id"), str)}
        for row in candidates:
            if not isinstance(row, dict) or row.get("assignee") != request.caller:
                continue
            under = _under(row, root, by_id, run, started, clock)
            if under is None: return types.HookReply.pass_through()
            if not under: continue
            next_bead = row["id"]
            message = str(row.get("title") or f"bead {next_bead}")
            remaining = TIMEOUT_MS / 1000 - (clock() - started)
            if remaining > 0: run(["atm", "task", "assign", request.caller, "--task-id", next_bead, message], timeout=remaining, check=False, capture_output=True, text=True)
            break
        return types.HookReply.pass_through()
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError): return types.HookReply.pass_through()


# fmt: on
if __name__ == "__main__":
    reply = hook(sys.stdin.read(), subprocess.run, time.monotonic)
    print(reply if isinstance(reply, str) else reply.to_json(types.Hook.TASK_CLOSE))
