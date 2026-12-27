"""Drive lite's real hook handlers with controlled inputs from its diagram specs (atm-bd compile hooks stage)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from atm_bd.collectors import Result
from atm_bd.models.beads import Bead
from atm_bd.models.route_contract import load_model, load_script
from atm_bd_types import Hook, HookReply, HookRequest, Refusal

OWNERS = {"caller": "dev", "qualified-caller": "dev@team", "target": "dev", "qualified-target": "dev@team"}
OWNERS |= {"other": "qa", "other-team": "dev@other", "unassigned": None}
# spec stem -> (template type, handler script, caller)
HOOKS = {
    "task-start": ("task-start", "route_owner.py", "dev"),
    "task-assign": ("dev-assignment", "route_owner.py", "lead"),
    "task-close": ("dev-close", "close_common.py", "dev"),
}


def shape(reply: dict) -> dict:
    error = reply.get("message", "").partition(":")[0]
    return {"result": reply["result"], "error": error, "actions": [a["command"] for a in reply.get("atm-action", [])]}


def request(scripts: Path, stem: str, s: dict) -> dict:
    kind, script, caller = HOOKS[stem]
    close = stem == "task-close"
    values = {"phase": "lite"} | ({"head": "a" * 40} if close else {})
    template = list(f"---\nmetadata:\n  type: {kind}\n---\nbody".encode())
    body = {"home_dir": "/tmp", "current_dir": "/repo", "caller_team": "team", "task_id": "t1"}
    source = {"raw_file_bytes": template, "var_file_values": values, "explicit_values": {}}
    body |= {"message_source": {"Template": source}}
    body |= {"to": {"agent": "dev", "team": "team"}} if stem == "task-assign" else {}
    body |= {"task_op": {"op": "close", "outcome": "completed"}} if close else {}
    envelope = {"hook": stem.replace("-", "."), "team": "team", "phase": "lite", "request": body}
    req = HookRequest.parse(json.dumps(envelope | {"caller": {"identity": caller, "team": "team"}}))
    owner = OWNERS.get(s["owner"])
    bead = {"id": "t1", "status": s.get("status", "closed"), "assignee": owner, "labels": ["stage:dev"]}
    run = load_script(scripts / script)
    run.__globals__["read"] = lambda *_args: {"t1": Bead.model_validate(bead)}
    reply = run(req, load_model("models.close:" + ("ShaEvidence" if close else "PhaseVars")).model_validate(values))
    out = HookReply.refused(reply) if isinstance(reply, Refusal) else reply
    return shape(json.loads(out.to_json(getattr(Hook, stem.upper().replace("-", "_")))))


def cron(scripts: Path, scenario: dict) -> dict:
    spec = importlib.util.spec_from_file_location("lite_cron_contract", scripts / "atm-bd-cron-impl.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows = [{"id": "t1", "status": "open"}] if scenario["ready"] == "dispatchable" else []

    def atm_call(*_args, **_kwargs):
        if scenario["command"] == "failed":
            raise RuntimeError("controlled failure")
        return []

    module.__dict__.update(
        close_parents=lambda *_a, **_k: ([], []),
        bd=SimpleNamespace(collect=lambda *_a, **_k: Result({"rows": rows})),
        json_call=atm_call,
        _raw=lambda *_a: {"phase-lead": "lead", "root": "abd-phase-lite"},
        nag_closed_tasks=lambda *_a, **_k: [],
        assign_actions=lambda _env, beads, *_a, **_k: ([{"command": "task.assign"}] if beads else [], []),
    )
    with patch.object(module.cron_collect, "worktrees_by_branch", lambda *_a, **_k: {}):
        try:
            return shape(module.run({"hook": "cron.tick", "phase": "lite", "team": "team"}))
        except RuntimeError as error:
            return shape({"result": "refused", "message": str(error)})


def adapters(root: Path) -> dict:
    """Map every lite diagram spec, relative to the profile root, to its controlled adapter."""
    scripts = root / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    return {
        f"diagrams/{path.name}": (lambda s, n=path.stem: request(scripts, n, s))
        if path.stem in HOOKS
        else (lambda s: cron(scripts, s))
        for path in sorted((root / "diagrams").glob("*.yaml"))
    }
