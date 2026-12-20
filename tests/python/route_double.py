"""Controlled route and ATM hook-module contract shared by tests."""

import json
import subprocess
import sys

from atm_bd.compiler.hook_contract import ATM_HOOK_MODULE_CONTRACT as _PRODUCTION_CONTRACT
from atm_bd.models import PhaseVars
from atm_bd_types import HookReply

__all__ = ["ATM_HOOK_MODULE_CONTRACT", "atm_envelope"]


ATM_HOOK_MODULE_CONTRACT = {
    "source": "https://github.com/randlee/atm-core/blob/develop/crates/atm-daemon-bootstrap/src/hook_runner.rs",
    "doctor_source": "https://github.com/randlee/atm-core/blob/develop/crates/atm-core/src/doctor/hooks.rs",
    **_PRODUCTION_CONTRACT,
    "argv": {"hook": ["{hook}"], "doctor": ["doctor"]},
    "cron_args_path": ("request", "args"),
    "envelope": {
        "schema_version": "1.1.0",
        "fields": ("schema_version", "hook", "team", "phase", "caller", "request", "custom"),
        "caller_fields": ("identity", "team", "host"),
        "task_request_fields": (
            "home_dir",
            "current_dir",
            "caller_team",
            "to",
            "message_source",
            "task_id",
            "task_op",
            "dry_run",
        ),
        "cron_request_fields": ("args", "created_by"),
    },
    "doctor_envelope": {
        "fields": ("schema_version", "hook", "team", "phase", "custom"),
        "schema_version": "1.1.0",
    },
}


def atm_envelope(hook: str, *, args: tuple[str, ...] = (), phase: str = "lite") -> dict:
    if hook == "doctor":
        return {
            "schema_version": ATM_HOOK_MODULE_CONTRACT["doctor_envelope"]["schema_version"],
            "hook": hook,
            "team": "team",
            "phase": phase,
            "custom": {},
        }
    cron = hook.startswith("cron.")
    caller: dict = {"identity": "cron", "team": "tool"} if cron else {"identity": "dev", "team": "team"}
    caller["host"] = None
    request = (
        {"args": list(args), "created_by": "cron"}
        if cron
        else {
            "home_dir": "/tmp",
            "current_dir": "/repo",
            "caller_team": "team",
            "to": {"agent": "dev", "team": "team"} if hook == "task.assign" else None,
            "message_source": {"Inline": "contract"},
            "task_id": "contract-task",
            "task_op": {"op": "close", "outcome": "completed"}
            if hook == "task.close"
            else {"op": "start"}
            if hook == "task.start"
            else None,
            "dry_run": False,
        }
    )
    return {
        "schema_version": ATM_HOOK_MODULE_CONTRACT["envelope"]["schema_version"],
        "hook": hook,
        "team": "team",
        "phase": phase,
        "caller": caller,
        "request": request,
        "custom": {},
    }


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
