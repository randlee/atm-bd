"""Drive lite's real hook handlers with controlled inputs from its diagram specs (atm-bd compile hooks stage)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

from atm_bd.models.beads import Bead
from atm_bd.models.route_contract import load_model, load_script
from atm_bd_types import Hook, HookReply, HookRequest, Refusal

OWNERS = {"caller": "dev", "qualified-caller": "dev@team", "target": "dev", "qualified-target": "dev@team"}
OWNERS |= {"other": "qa", "other-team": "dev@other", "unassigned": None}
# spec -> (hook, template type, model, handler script, caller)
HOOKS = {
    "task-start.yaml": (Hook.TASK_START, "task-start", "PhaseVars", "route_owner.py", "dev"),
    "task-assign.yaml": (Hook.TASK_ASSIGN, "dev-assignment", "PhaseVars", "route_owner.py", "lead"),
    "task-close.yaml": (Hook.TASK_CLOSE, "dev-close", "ShaEvidence", "close_common.py", "dev"),
}


def request(scripts: Path, name: str, s: dict) -> dict:
    hook, template_type, model, script, caller = HOOKS[name]
    hook_name = name.removesuffix(".yaml").replace("-", ".")
    values = {"phase": "lite"} | ({"head": "a" * 40, "status": s["status"]} if hook == Hook.TASK_CLOSE else {})
    who = {"identity": caller, "team": "team"}
    req = HookRequest.parse(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "hook": hook_name,
                "team": "team",
                "phase": "lite",
                "caller": who,
                "request": {
                    "home_dir": "/tmp",
                    "current_dir": "/repo",
                    "caller_identity": caller,
                    "caller_team": "team",
                    "to": {"agent": "dev", "team": "team"} if hook == Hook.TASK_ASSIGN else None,
                    "task_id": "t1",
                    "task_op": {"op": "close", "outcome": "completed"} if hook == Hook.TASK_CLOSE else None,
                    "message_source": {
                        "Template": {
                            "raw_file_bytes": list(f"---\nmetadata:\n  type: {template_type}\n---\nbody".encode()),
                            "var_file_values": values,
                            "explicit_values": {},
                        }
                    },
                },
            }
        )
    )
    assert isinstance(req, HookRequest)
    labels = {"labels": ["stage:dev"], "metadata": {"phase": "lite"}}
    bead = Bead.model_validate(
        {"id": "t1", "status": values.get("status", "closed"), "assignee": OWNERS.get(s["owner"], s["owner"])} | labels
    )
    run = load_script(scripts / script)
    run.__globals__["read"] = lambda req, ids, deadline: {"t1": bead}
    reply = run(req, load_model(f"models.close:{model}").model_validate(values))
    reply = json.loads((HookReply.refused(reply) if isinstance(reply, Refusal) else reply).to_json(hook))
    return {"result": reply["result"], "error": reply.get("message", "").partition(":")[0]} | (
        {"actions": [a["command"] for a in reply.get("atm-action", [])]} if hook == Hook.TASK_CLOSE else {}
    )


def cron(scripts: Path, scenario: dict) -> dict:
    spec = importlib.util.spec_from_file_location("lite_cron_contract", scripts / "atm-bd-cron-impl.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    class FakeBd:
        def __init__(self, *_args, **_kwargs):
            pass

        def phase(self, _phase, **_kwargs):
            return [{"id": "t1", "status": "open"}] if scenario["ready"] == "dispatchable" else []

    def atm_call(*_args, **_kwargs):
        if scenario["command"] == "failed":
            raise RuntimeError("controlled failure")
        return []

    module.close_parents = lambda *_args, **_kwargs: ([], [])
    module.Bd = FakeBd
    module._atm = atm_call
    module._raw = lambda *_args: {"phase-lead": "lead"}
    module.nag_closed_tasks = lambda *_args, **_kwargs: []
    module.assign_actions = lambda _env, beads, *_args, **_kwargs: ([{"command": "task.assign"}] if beads else [], [])
    old_worktrees = module.cron_collect.worktrees_by_branch
    module.cron_collect.worktrees_by_branch = lambda *_args, **_kwargs: {}
    try:
        reply = module.run({"hook": "cron.tick", "phase": "lite", "team": "team"})
    except RuntimeError as error:
        reply = {"result": "refused", "message": str(error)}
    finally:
        module.cron_collect.worktrees_by_branch = old_worktrees
    return {
        "result": reply["result"],
        "error": reply.get("message", "").partition(":")[0],
        "actions": [action["command"] for action in reply.get("atm-action", [])],
    }


def adapters(root: Path) -> dict:
    """Map every lite diagram spec, relative to the profile root, to its controlled adapter."""
    scripts = root / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    return {
        f"diagrams/{path.name}": (lambda s, n=path.name: request(scripts, n, s))
        if path.name in HOOKS
        else (lambda s: cron(scripts, s))
        for path in sorted((root / "diagrams").glob("*.yaml"))
    }
