"""Controlled route and ATM hook-module contract shared by tests."""

import json
import subprocess
import sys

from atm_bd.hook_contract import ATM_HOOK_MODULE_CONTRACT, atm_envelope
from atm_bd.models import PhaseVars
from atm_bd_types import HookReply

__all__ = ["ATM_HOOK_MODULE_CONTRACT", "atm_envelope"]


class SampleVars(PhaseVars):
    finding: str

    def ids(self) -> list[str]:
        return [self.finding]


def run(req, variables, beads):
    return HookReply.not_applicable()


REQUEST = {"hook": "task.close"}
BEADS = {"p-phase-x.1": {"id": "p-phase-x.1"}}


def exercise(module, cwd, cron_arg, *, phase="lite"):
    """Drive an ATM module with controlled inputs; raises if it violates the reply contract."""
    replies = {}
    for hook in ("task.start", "doctor", "cron.tick", "cron.stop"):
        envelope = atm_envelope(hook, args=(str(cron_arg),), phase=phase)
        argv = ATM_HOOK_MODULE_CONTRACT["argv"]["doctor" if hook == "doctor" else "hook"]
        run = subprocess.run(
            [sys.executable, str(module), *[arg.format(hook=hook) for arg in argv]],
            input=json.dumps(envelope),
            text=True,
            capture_output=True,
            cwd=cwd,
            timeout=30,
            check=True,
        )
        replies[hook] = json.loads(run.stdout)
    return replies
