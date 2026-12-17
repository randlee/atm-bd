"""Controlled route and ATM hook-module contract shared by tests."""

from atm_bd.models import PhaseVars
from atm_bd_types import HookReply

ATM_HOOK_MODULE_CONTRACT = {
    "source": "https://github.com/randlee/atm-core/blob/develop/crates/atm-daemon-bootstrap/src/hook_runner.rs",
    "doctor_source": "https://github.com/randlee/atm-core/blob/develop/crates/atm-core/src/doctor/hooks.rs",
    "timeouts": {"hook": {"TIMEOUT_MS": 2500}, "cron": {"CRON_TIMEOUT_MS": 30000}},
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


def atm_envelope(hook: str, *, args: tuple[str, ...] = ()) -> dict:
    if hook == "doctor":
        return {
            "schema_version": ATM_HOOK_MODULE_CONTRACT["doctor_envelope"]["schema_version"],
            "hook": hook,
            "team": "team",
            "phase": "lite",
            "custom": {},
        }
    cron = hook.startswith("cron.")
    caller = {"identity": "cron", "team": "tool"} if cron else {"identity": "dev", "team": "team"}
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
        "phase": "lite",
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
