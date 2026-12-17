"""Exercise the installed profile router through typed lite handlers."""

import json
from pathlib import Path

import pytest
from atm_bd.routes import route
from atm_bd_types import HookRequest

ROOT = Path(__file__).resolve().parents[1]


class FakeBd:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def show(self, ids):
        self.calls.append(ids)
        return [self.rows[key] for key in ids if key in self.rows]


def invoke(
    tmp_path,
    hook,
    template_type,
    stage,
    values,
    *,
    outcome="completed",
    task="p-lite.task",
):
    phase = tmp_path / ".atm-bd/phase-lite.toml"
    phase.parent.mkdir(exist_ok=True)
    phase.write_text(
        'phase = "lite"\nroot = "p-lite"\n[plugin]\nprofile = "atm-bd-lite"\n'
    )
    body = json.loads(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "hook": hook,
                "team": "team",
                "phase": "lite",
                "caller": {"identity": "dev", "team": "team"},
                "request": {
                    "home_dir": str(tmp_path),
                    "current_dir": str(tmp_path),
                    "caller_identity": "dev",
                    "caller_team": "team",
                    "task_id": task,
                    "task_op": {"op": "close", "outcome": outcome}
                    if hook == "task.close"
                    else None,
                    "to": {"agent": "dev", "team": "team"}
                    if hook == "task.assign"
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
    )
    req = HookRequest.parse(json.dumps(body))
    assert isinstance(req, HookRequest)
    rows = {
        task: {
            "id": task,
            "status": "closed",
            "assignee": "dev",
            "labels": [stage],
            "metadata": {"phase": "lite", "sprint_bead": "p-lite.sprint"},
        },
        "p-lite.sprint": {"id": "p-lite.sprint", "dependencies": []},
    }
    bd = FakeBd(rows)
    reply = route(req, hook, tmp_path, bd=bd)
    return json.loads(reply.to_json(None)), bd


@pytest.mark.parametrize(
    "hook,kind,stage,values,outcome",
    [
        (
            "task.close",
            "dev-close",
            "stage:dev",
            {"phase": "lite", "head": "a" * 40},
            "completed",
        ),
        (
            "task.close",
            "dev-close",
            "stage:fix",
            {"phase": "lite", "sha": "a" * 40},
            "completed",
        ),
        (
            "task.close",
            "land-close",
            "stage:land",
            {"phase": "lite", "head": "a" * 40},
            "completed",
        ),
        (
            "task.close",
            "qa-pass",
            "stage:qa",
            {"phase": "lite", "sprint": "p-lite.sprint", "ids": []},
            "completed",
        ),
        (
            "task.close",
            "qa-findings",
            "stage:qa",
            {"phase": "lite", "sprint": "p-lite.sprint", "ids": []},
            "completed",
        ),
        ("task.close", "triage-close", "stage:triage", {"phase": "lite"}, "completed"),
        ("task.close", "audit-close", "stage:audit", {"phase": "lite"}, "completed"),
        ("task.close", "review-close", "stage:review", {"phase": "lite"}, "completed"),
        (
            "task.close",
            "task-refused",
            "stage:dev",
            {"phase": "lite", "reason_md": "blocked"},
            "refused",
        ),
        ("task.start", "task-start", "stage:dev", {"phase": "lite"}, "completed"),
        ("task.assign", "dev-assignment", "stage:dev", {"phase": "lite"}, "completed"),
        ("task.assign", "qa-assignment", "stage:dev", {"phase": "lite"}, "completed"),
        (
            "task.assign",
            "triage-assignment",
            "stage:dev",
            {"phase": "lite"},
            "completed",
        ),
    ],
)
def test_lite_router_e2e(tmp_path, hook, kind, stage, values, outcome):
    reply, bd = invoke(tmp_path, hook, kind, stage, values, outcome=outcome)
    assert reply["result"] in ("handled", "pass-through")
    assert len(bd.calls) == 1


def test_lite_start_registers_one_core_router_per_hook_and_phase(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from atm_bd import plugins
    from atm_bd.profile import context
    from atm_bd_lite import PhaseProfile

    config = SimpleNamespace(
        phase="lite",
        team="team",
        phase_lead="lead",
        plugin=SimpleNamespace(profile="atm-bd-lite", settings={}),
        external_repo=None,
    )
    (tmp_path / ".atm-bd/phase-lite.toml").parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / ".atm-bd/phase-lite.toml").write_text(
        'phase="lite"\n[plugin]\nprofile="atm-bd-lite"\n'
    )
    ctx = context("atm-bd-lite", tmp_path, config)
    monkeypatch.setattr(plugins, "registry", lambda: {"atm-bd-lite": ROOT})
    commands = [*PhaseProfile().start(ctx)]
    config.phase = "other"
    commands.extend(PhaseProfile().start(ctx))
    route_hook = Path(__import__("atm_bd").__file__).with_name("route_hook.py")
    hooks = [cmd for cmd in commands if cmd[:3] == ["atm", "hook", "register"]]
    assert len(hooks) == 6
    assert all(cmd[cmd.index("--module") + 1] == str(route_hook) for cmd in hooks)
    assert len({(cmd[3], cmd[cmd.index("--phase") + 1]) for cmd in hooks}) == 6
