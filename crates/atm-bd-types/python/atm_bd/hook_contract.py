"""ATM hook module rules, from atm-core daemon bootstrap hook_runner.rs."""

import ast
import json
import subprocess
import sys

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


def timeout_issues(module, kind):
    declarations = {}
    for node in ast.parse(module.read_text()).body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(target, ast.Name):
                    declarations.setdefault(target.id, []).append(node.value)
    rules = ATM_HOOK_MODULE_CONTRACT["timeouts"]["hook"] | (
        ATM_HOOK_MODULE_CONTRACT["timeouts"]["cron"] if kind == "cron" else {}
    )
    return [
        name
        for name in rules
        if len(declarations.get(name, [])) != 1
        or not isinstance(declarations[name][0], ast.Constant)
        or type(declarations[name][0].value) is not int
    ]


def exercise(module, cwd, cron_arg, *, phase="lite"):
    """Drive an ATM module with controlled inputs; raises if it violates the reply contract."""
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
        reply = json.loads(run.stdout)
        if (
            not isinstance(reply, dict)
            or (hook == "doctor" and reply.get("success") is not True)
            or (hook == "cron.stop" and type(reply.get("stop")) is not bool)
            or (hook == "cron.tick" and reply.get("result") != "pass-through")
            or (
                hook == "task.start"
                and reply.get("result") not in ("pass-through", "not-applicable", "handled", "refused")
            )
        ):
            raise ValueError(f"{module}: invalid {hook} reply")
