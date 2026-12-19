"""Exercise the installed profile router through typed lite handlers."""

import json
import tomllib
from pathlib import Path
from unittest.mock import patch

import pytest
from atm_bd.bd import Bd
from atm_bd.routes import route
from atm_bd_types import HookReply, HookRequest, Refusal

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
    template_file=None,
    status="closed",
    phase_name="lite",
    root="p-lite",
    bead_metadata=None,
):
    phase = tmp_path / f".atm-bd/phase-{phase_name}.toml"
    phase.parent.mkdir(exist_ok=True)
    phase.write_text(
        f'phase = "{phase_name}"\nroot = "{root}"\n[plugin]\nprofile = "atm-bd-lite"\n'
    )
    body = json.loads(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "hook": hook,
                "team": "team",
                "phase": phase_name,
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
                                (ROOT / "templates" / template_file).read_bytes()
                                if template_file
                                else f"---\nmetadata:\n  type: {template_type}\n---\nbody".encode()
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
            "status": status,
            "assignee": "dev",
            "labels": [stage],
            "metadata": bead_metadata
            or {"phase": phase_name, "sprint_bead": "p-lite.sprint"},
        },
        "p-lite.sprint": {"id": "p-lite.sprint", "dependencies": []},
    }
    bd = FakeBd(rows)
    with patch.object(Bd, "show", lambda self, ids: bd.show(ids)):
        reply = route(req, hook, tmp_path)
    if isinstance(reply, Refusal):
        reply = HookReply.refused(reply)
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
    assert len(bd.calls) >= 1


@pytest.mark.parametrize(
    "template,stage",
    [
        ("dev.xml.j2", "stage:dev"),
        ("qa.xml.j2", "stage:qa"),
        ("triage-assignment.xml.j2", "stage:triage"),
        ("land-assignment.xml.j2", "stage:land"),
        ("phase-review.xml.j2", "stage:review"),
        ("findings-audit.xml.j2", "stage:audit"),
        ("phase-report.xml.j2", "stage:report"),
    ],
)
def test_assignment_router_e2e_uses_shipped_templates(tmp_path, template, stage):
    reply, bd = invoke(
        tmp_path,
        "task.assign",
        "ignored-synthetic-type",
        stage,
        {"phase": "lite"},
        template_file=template,
    )
    assert reply["result"] == "pass-through"
    assert len(bd.calls) >= 1


def test_phase_review_close_routes_from_phase_end_formula_metadata(
    tmp_path, compose_render
):
    import json

    profile = ROOT
    request = json.loads((profile / "tests/phase-end-examples.json").read_text())
    rendered = compose_render(
        profile,
        "formulas/phase-end.formula.toml.j2",
        profile / "tests/phase-end-examples.json",
    )
    formula = tomllib.loads(rendered.stdout)
    review = next(step for step in formula["steps"] if step["id"] == "phase_review")
    metadata = review["metadata"]
    assert "sprint_bead" not in metadata
    phase_name = metadata["phase"]
    root = request["parent"]
    task = f"{root}.{request['ref']}-phase_review"
    values = {
        "phase": phase_name,
        "ids": [],
        "findings": [],
        "warning": "",
        "identity": "qa",
        "team": "atm-bd",
    }
    assignment = (ROOT / "templates/phase-review.xml.j2").read_text()
    assert (
        "--template {{ templates | string | cdata_escape }}/review-close.md.j2"
        in assignment
    )
    assert (
        "'{phase:$phase,ids:[],findings:[],warning:$warning,identity:$identity,team:$team}'"
        in assignment
    )

    refused, _ = invoke(
        tmp_path,
        "task.close",
        "ignored-synthetic-type",
        "stage:review",
        values,
        task=task,
        template_file="review-close.md.j2",
        status="in_progress",
        phase_name=phase_name,
        root=root,
        bead_metadata=metadata,
    )
    assert refused["result"] == "refused"
    assert refused["message"].startswith("BEAD_NOT_CLOSED:")
    handled, _ = invoke(
        tmp_path,
        "task.close",
        "ignored-synthetic-type",
        "stage:review",
        values,
        task=task,
        template_file="review-close.md.j2",
        phase_name=phase_name,
        root=root,
        bead_metadata=metadata,
    )
    assert handled["result"] == "handled"
    assert [action["command"] for action in handled["atm-action"]] == [
        "task.close",
        "cron.trigger",
    ]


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
    route_hook = Path.home() / ".local/share/atm-bd/route_hook.py"
    hooks = [cmd for cmd in commands if cmd[:3] == ["atm", "hook", "register"]]
    assert len(hooks) == 6
    assert all(cmd[cmd.index("--module") + 1] == str(route_hook) for cmd in hooks)
    assert len({(cmd[3], cmd[cmd.index("--phase") + 1]) for cmd in hooks}) == 6


@pytest.mark.parametrize(
    "hook,result",
    [("cron.tick", {"result": "pass-through"}), ("cron.stop", {"stop": False})],
)
def test_lite_cron_uses_registered_args_from_atm_envelope(
    tmp_path, monkeypatch, capsys, hook, result
):
    import io
    import sys
    from types import SimpleNamespace

    from atm_bd import plugins, route_hook
    from atm_bd.profile import context
    from atm_bd_lite import PhaseProfile

    config = SimpleNamespace(
        phase="lite",
        team="team",
        phase_lead="lead",
        plugin=SimpleNamespace(profile="atm-bd-lite", settings={}),
        external_repo=None,
    )
    phase = tmp_path / ".atm-bd/phase-lite.toml"
    phase.parent.mkdir()
    phase.write_text('phase="lite"\n[plugin]\nprofile="atm-bd-lite"\n')
    monkeypatch.setattr(plugins, "registry", lambda: {"atm-bd-lite": ROOT})
    ctx = context("atm-bd-lite", tmp_path, config)
    registration = next(
        command
        for command in PhaseProfile().start(ctx)
        if command[:3] == ["atm", "cron", "start"]
    )
    registered_args = registration[registration.index("--arg") + 1 :]
    called = []

    def run_path(module, run_name):
        called.append((module, run_name))
        print(json.dumps(result))

    monkeypatch.setattr(route_hook.runpy, "run_path", run_path)
    monkeypatch.setattr(sys, "argv", [str(route_hook.__file__), "--worker", hook])
    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(json.dumps({"hook": hook, "request": {"args": registered_args}})),
    )
    route_hook.main()

    assert json.loads(capsys.readouterr().out) == result
    resolved = str(
        Path(__import__("atm_bd_lite").__file__).parent.parent / registered_args[0]
    )
    assert called == [(resolved, "__main__")]


def test_every_assignment_template_starts_with_task_start_template():
    for name in (
        "dev.xml.j2",
        "qa.xml.j2",
        "triage-assignment.xml.j2",
        "land-assignment.xml.j2",
        "phase-review.xml.j2",
        "findings-audit.xml.j2",
        "phase-report.xml.j2",
    ):
        text = (ROOT / "templates" / name).read_text()
        assert "atm task start" in text
        assert (
            "--template {{ templates | string | cdata_escape }}/task-start.md.j2 --vars -"
            in text
        )
