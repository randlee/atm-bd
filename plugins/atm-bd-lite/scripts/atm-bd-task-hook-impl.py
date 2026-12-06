# /// script
# requires-python = ">=3.11"
# dependencies = ["atm-bd-types==0.4.0"]
# ///
"""Lite task.close H8: reject a completed close only when its bead is open."""

TIMEOUT_MS = 2500
BD_SHOW_TIMEOUT_SECONDS = 1.5

import json
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

from atm_bd.beads import _not_found
from atm_bd.doctor import doctor_reply
from atm_bd_types import ErrorId, Hook, HookReply, HookRequest, Refusal, load_phase_config


def hook(raw: str, run: Callable[..., subprocess.CompletedProcess[str]]) -> HookReply | str:
    doctor = doctor_reply(raw)
    if doctor is not None:
        return json.dumps(doctor)
    request = HookRequest.parse(raw)
    if isinstance(request, Refusal):
        return HookReply.refused(request)
    envelope = json.loads(raw)
    task_op = envelope.get("request", {}).get("task_op", {})
    if task_op.get("outcome") != "completed":
        return HookReply.pass_through()
    path = Path.cwd().resolve() / ".atm-bd" / f"phase-{request.phase}.toml"
    config = load_phase_config(str(path))
    if isinstance(config, Refusal) or config.plugin.profile != "atm-bd-lite":
        return HookReply.not_applicable()
    started = time.monotonic()
    try:
        bead = run(["bd", "show", request.task_id, "--json"], timeout=BD_SHOW_TIMEOUT_SECONDS,
                   check=False, capture_output=True, text=True)
        if bead.returncode and _not_found(f"{bead.stderr}\n{bead.stdout}"):
            return HookReply.not_applicable()
        if bead.returncode:
            return HookReply.refused(Refusal(
                ErrorId.CACHE_UNAVAILABLE, phase=request.phase,
                reason=f"unable to verify {request.task_id}: {bead.stderr.strip()}",
            ))
        rows = json.loads(bead.stdout)
        if not rows:
            return HookReply.not_applicable()
        if rows[0].get("status") != "closed":
            return HookReply.refused(Refusal(
                ErrorId.BEAD_NOT_CLOSED, bead=request.task_id,
            ))
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as error:
        return HookReply.refused(Refusal(
            ErrorId.CACHE_UNAVAILABLE, phase=request.phase,
            reason=f"unable to verify {request.task_id}: {error}",
        ))
    try:
        remaining = TIMEOUT_MS / 1000 - (time.monotonic() - started)
        if remaining <= 0:
            print("H8: close verified; no time remains to check ready work", file=sys.stderr)
            return HookReply.pass_through()
        ready = run(["bd", "ready", "--json"], timeout=remaining, check=False,
                    capture_output=True, text=True)
        if ready.returncode:
            print(f"H8: close verified; ready check failed: {ready.stderr.strip()}", file=sys.stderr)
            return HookReply.pass_through()
        candidates = json.loads(ready.stdout)
        if candidates:
            next_bead = candidates[0]["id"]
            remaining = TIMEOUT_MS / 1000 - (time.monotonic() - started)
            if remaining > 0:
                assigned = run(["atm", "task", "assign", request.caller,
                                "--task-id", next_bead],
                               timeout=remaining, check=False, capture_output=True, text=True)
                if assigned.returncode:
                    print(f"H8: close verified; assignment failed: {assigned.stderr.strip()}", file=sys.stderr)
        return HookReply.pass_through()
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as error:
        print(f"H8: close verified; follow-up check failed: {error}", file=sys.stderr)
        return HookReply.pass_through()


def main() -> None:
    reply = hook(sys.stdin.read(), subprocess.run)
    print(reply if isinstance(reply, str) else reply.to_json(Hook.TASK_CLOSE))


if __name__ == "__main__":
    main()
