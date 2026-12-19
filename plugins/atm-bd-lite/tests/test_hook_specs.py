"""Check each lite hook spec against its production handler with controlled inputs."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest
import yaml
from atm_bd import hook_check
from atm_bd.models.beads import Bead
from atm_bd.models.route_contract import load_model, load_script
from atm_bd_types import Hook, HookReply, HookRequest, Refusal

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))


def request(
    hook, template_type, values, *, owner="dev", caller="dev", outcome="completed"
):
    raw = json.dumps(
        {
            "schema_version": "1.0.0",
            "hook": hook,
            "team": "team",
            "phase": "lite",
            "caller": {"identity": caller, "team": "team"},
            "request": {
                "home_dir": "/tmp",
                "current_dir": "/repo",
                "caller_identity": caller,
                "caller_team": "team",
                "to": {"agent": "dev", "team": "team"}
                if hook == "task.assign"
                else None,
                "task_id": "t1",
                "task_op": {"op": "close", "outcome": outcome}
                if hook == "task.close"
                else None,
                "message_source": {
                    "Template": {
                        "raw_file_bytes": list(
                            f"---\nmetadata:\n  type: {template_type}\n---\nbody".encode()
                        ),
                        "var_file_values": values,
                        "explicit_values": {},
                    }
                },
            },
        }
    )
    req = HookRequest.parse(raw)
    assert isinstance(req, HookRequest)
    vars = load_model(
        "models.close:"
        + (
            "PhaseVars"
            if hook == "task.start"
            else "PhaseVars"
            if hook == "task.assign"
            else "Refused"
            if outcome == "refused"
            else "ShaEvidence"
        )
    ).model_validate(values)
    bead = Bead.model_validate(
        {
            "id": "t1",
            "status": values.get("status", "closed"),
            "assignee": owner,
            "labels": ["stage:dev"],
            "metadata": {"phase": "lite"},
        }
    )
    script = (
        "route_owner.py"
        if hook == "task.start"
        else "route_owner.py"
        if hook == "task.assign"
        else "close_common.py"
    )
    run = load_script(SCRIPTS / script)
    run.__globals__["read"] = lambda req, ids, deadline: {"t1": bead}
    reply = run(req, vars)
    if isinstance(reply, Refusal):
        reply = HookReply.refused(reply)
    return json.loads(
        reply.to_json(
            Hook.TASK_CLOSE
            if hook == "task.close"
            else Hook.TASK_START
            if hook == "task.start"
            else Hook.TASK_ASSIGN
        )
    )


def owner_name(value):
    return {
        "caller": "dev",
        "qualified-caller": "dev@team",
        "target": "dev",
        "qualified-target": "dev@team",
        "other": "qa",
        "other-team": "dev@other",
        "unassigned": None,
    }.get(value, value)


def adapter(spec_name):
    if spec_name == "task-start.yaml":

        def start(s):
            reply = request(
                "task.start",
                "task-start",
                {"phase": "lite"},
                owner=owner_name(s["owner"]),
            )
            return {
                "result": reply["result"],
                "error": reply.get("message", "").partition(":")[0],
            }

        return start
    if spec_name == "task-assign.yaml":

        def assign(s):
            reply = request(
                "task.assign",
                "dev-assignment",
                {"phase": "lite"},
                owner=owner_name(s["owner"]),
                caller="lead",
            )
            return {
                "result": reply["result"],
                "error": reply.get("message", "").partition(":")[0],
            }

        return assign
    if spec_name == "task-close.yaml":

        def close(s):
            reply = request(
                "task.close",
                "dev-close",
                {"phase": "lite", "head": "a" * 40, "status": s["status"]},
                owner=owner_name(s["owner"]),
            )
            return {
                "result": reply["result"],
                "error": reply.get("message", "").partition(":")[0],
                "actions": [a["command"] for a in reply.get("atm-action", [])],
            }

        return close
    return cron_adapter


def cron_adapter(scenario):
    path = SCRIPTS / "atm-bd-cron-impl.py"
    spec = importlib.util.spec_from_file_location("lite_cron_contract", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    old = {
        name: getattr(module, name)
        for name in (
            "close_parents",
            "Bd",
            "_atm",
            "_raw",
            "nag_closed_tasks",
            "assign_actions",
        )
    }

    class FakeBd:
        def __init__(self, *_args, **_kwargs):
            pass

        def phase(self, _phase, **_kwargs):
            return (
                [{"id": "t1", "status": "open"}]
                if scenario["ready"] == "dispatchable"
                else []
            )

    def atm_call(*_args, **_kwargs):
        if scenario["command"] == "failed":
            raise RuntimeError("controlled failure")
        return []

    module.close_parents = lambda *_args, **_kwargs: ([], [])
    module.Bd = FakeBd
    module._atm = atm_call
    module._raw = lambda *_args: {"phase-lead": "lead"}
    module.nag_closed_tasks = lambda *_args, **_kwargs: []
    module.assign_actions = lambda _env, beads, *_args, **_kwargs: (
        [{"command": "task.assign"}] if beads else [],
        [],
    )
    old_worktrees = module.cron_collect.worktrees_by_branch
    module.cron_collect.worktrees_by_branch = lambda *_args, **_kwargs: {}
    try:
        reply = module.run({"hook": "cron.tick", "phase": "lite", "team": "team"})
    except RuntimeError as error:
        reply = {"result": "refused", "message": str(error)}
    finally:
        module.cron_collect.worktrees_by_branch = old_worktrees
        for name, value in old.items():
            setattr(module, name, value)
    return {
        "result": reply["result"],
        "error": reply.get("message", "").partition(":")[0],
        "actions": [action["command"] for action in reply.get("atm-action", [])],
    }


@pytest.mark.parametrize(
    "name", ["task-start.yaml", "task-assign.yaml", "task-close.yaml", "cron.yaml"]
)
def test_lite_hook_specs_match_real_handlers(name):
    spec = yaml.safe_load((ROOT / "diagrams" / name).read_text())
    checks = hook_check.check(spec, adapter(name))
    assert all(item["ok"] for item in checks), json.dumps(
        [item for item in checks if not item["ok"]], indent=2
    )
