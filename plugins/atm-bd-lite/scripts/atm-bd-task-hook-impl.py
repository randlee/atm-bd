# /// script
# requires-python = ">=3.11"
# dependencies = ["atm-bd-types==0.4.0"]
# ///
"""Lite task.close: verify the bead closed, then dispatch its next ready bead."""

TIMEOUT_MS = 2500

import json
import subprocess
import sys
from collections.abc import Callable

from atm_bd_types import ErrorId, Hook, HookReply, HookRequest, Refusal


def hook(raw: str, run: Callable[..., subprocess.CompletedProcess[str]]) -> HookReply:
    request = HookRequest.parse(raw)
    if isinstance(request, Refusal):
        return HookReply.refused(request)
    try:
        bead = run(["bd", "show", request.task_id, "--json"], timeout=1, check=True,
                   capture_output=True, text=True)
        rows = json.loads(bead.stdout)
        if not rows or rows[0].get("status") != "closed":
            return HookReply.refused(Refusal(ErrorId.BEAD_NOT_CLOSED, bead=request.task_id))
        ready = run(["bd", "ready", "--json", "--assignee", request.caller, "-n", "1"],
                    timeout=1, check=True, capture_output=True, text=True)
        candidates = json.loads(ready.stdout)
        if candidates:
            next_bead = candidates[0]["id"]
            run(["atm", "task", "assign", request.caller, next_bead, "--task-id", next_bead,
                 "--as", request.caller], timeout=1, check=True, capture_output=True, text=True)
        return HookReply.pass_through()
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as error:
        return HookReply.refused(Refusal(ErrorId.CACHE_UNAVAILABLE, phase=request.phase, reason=str(error)))


def main() -> None:
    print(hook(sys.stdin.read(), subprocess.run).to_json(Hook.TASK_CLOSE))


if __name__ == "__main__":
    main()
