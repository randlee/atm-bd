"""The copied validator checks deterministic phase snapshots and offline input."""

import json
from pathlib import Path

import pytest
from atm_bd import bead_models, validate_plan


def _snapshot(tmp_path):
    phase = tmp_path / ".atm-bd/phase-p.toml"
    phase.parent.mkdir()
    phase.write_text('[plugin]\nprofile = "atm-bd-lite"\n')
    root = {"id": "t-phase-p", "status": "open", "labels": ["phase-p"], "metadata": {"integration_branch": "main"}}
    stack = {
        "id": "t-phase-p.stack",
        "parent": "t-phase-p",
        "status": "open",
        "labels": ["phase-p", "stage:stack"],
        "metadata": {"trunk": "main", "stack_number": None, "layers": []},
    }
    sprint = {
        "id": "t-p-1",
        "parent": "t-phase-p",
        "status": "open",
        "labels": ["phase-p", "stage:sprint"],
        "description": "## Deliverables\n1. Implement.\n",
        "acceptance_criteria": "done",
        "metadata": {
            "requirements": ["NONE"],
            "adrs": ["NONE"],
            "worktree": "/w",
            "branch": "feature/a",
            "pr_target": "main",
            "difficulty": "normal",
        },
    }
    return [root, stack, sprint]


def _check(tmp_path, beads, rows=None, reviewers=None):
    config = {"root": "t-phase-p", "integration_branch": "main", "plan": "plan.jsonl", "lead": "lead"}
    problems = []
    data = validate_plan.Beads(validate_plan.bead_rows(beads), None, "p")
    validate_plan.check(
        data,
        config,
        rows if rows is not None else [{"sprint": "p-1", "depends_on": []}],
        problems,
        False,
        tmp_path,
        reviewers if reviewers is not None else ["qa"],
    )
    return problems


def test_check_passes_and_reports_missing_extra_branch_and_stack(tmp_path):
    beads = _snapshot(tmp_path)
    assert _check(tmp_path, beads) == []
    assert any("no sprint bead" in p for p in _check(tmp_path, beads, [{"sprint": "p-2", "depends_on": []}]))
    assert any("plan file does not list" in p for p in _check(tmp_path, beads, []))
    beads[0]["metadata"]["integration_branch"] = "other"
    assert any("integration_branch" in p for p in _check(tmp_path, beads))
    beads[0]["metadata"]["integration_branch"] = "main"
    beads[1]["metadata"]["trunk"] = "other"
    assert any("stack bead" in p for p in _check(tmp_path, beads))


def test_check_dependency_and_schema(tmp_path):
    beads = _snapshot(tmp_path)
    second = dict(beads[2], id="t-p-2")
    beads.append(second)
    rows = [{"sprint": "p-1", "depends_on": []}, {"sprint": "p-2", "depends_on": ["p-1"]}]
    assert any("missing blocks edge" in p for p in _check(tmp_path, beads, rows))
    second["dependencies"] = [{"type": "blocks", "depends_on_id": "t-p-1"}]
    assert _check(tmp_path, beads, rows) == []
    second["metadata"] = {"difficulty": "invalid"}
    assert any("t-p-2:" in p for p in _check(tmp_path, beads, rows))
    assert validate_plan.plan_io.parse_plan('{"sprint":"bad name"}\n')[1]
    assert not validate_plan.plan_io.parse_plan('{"sprint":"p-1"}\n')[1]


def test_doctor_fails_closed(monkeypatch):
    monkeypatch.setattr(validate_plan.Bd, "doctor", lambda self: {"overall_ok": True, "checks": []})
    validate_plan.doctor()
    monkeypatch.setattr(validate_plan.Bd, "doctor", lambda self: {"overall_ok": False, "checks": [{"status": "error"}]})
    with pytest.raises(validate_plan.CannotRun, match="run bd doctor"):
        validate_plan.doctor()
    monkeypatch.setattr(validate_plan.Bd, "doctor", lambda self: {"checks": []})
    with pytest.raises(validate_plan.CannotRun, match="run bd doctor"):
        validate_plan.doctor()


def test_lite_model_and_closed_evidence():
    fields = {
        key: "x"
        for key in (
            "phase",
            "sprint",
            "sprint_bead",
            "stack",
            "stack_bead",
            "branch",
            "worktree",
            "pr_target",
            "base",
            "checked_bead",
            "checked_title",
            "qa_bead",
            "phase_feature",
            "lint_command",
            "policy_path",
        )
    }
    fields.update(role="dev", difficulty="normal")
    row = {"id": "dev", "labels": ["stage:dev"], "status": "open", "metadata": fields}
    assert not bead_models.problems(row, bead_models.LiteDevBead)
    assert bead_models.problems(row, bead_models.DevBead)
    fix = dict(
        row,
        metadata=dict(fields, role="fix", finding_ref="f", severity="blocking", reviewer="qa", found_at_commit="abc"),
    )
    qa = dict(row, metadata=dict(fields, role="qa", round=1, reviewers_round1=["qa"]))
    for bead, lite, full in (
        (fix, bead_models.LiteFixBead, bead_models.FixBead),
        (qa, bead_models.LiteQaBead, bead_models.QaBead),
    ):
        assert not bead_models.problems(bead, lite)
        assert bead_models.problems(bead, full)
    row["status"] = "closed"
    assert any("commit" in error for error in bead_models.validate_phase([row], "atm-bd-lite"))


def test_schema_exports_match_models():
    root = Path(__file__).resolve().parents[2] / "python/atm_bd/skills/atm-beads/schemas"
    for path in root.glob("*.schema.json"):
        assert (
            json.loads(path.read_text())
            == bead_models.MODELS[path.name.removesuffix(".schema.json")].model_json_schema()
        )


def test_check_reviewers_against_registered_identities(tmp_path):
    beads = _snapshot(tmp_path)
    fields = {
        key: "x"
        for key in (
            "phase",
            "sprint",
            "sprint_bead",
            "stack",
            "stack_bead",
            "branch",
            "worktree",
            "pr_target",
            "base",
            "checked_bead",
            "checked_title",
            "qa_bead",
            "phase_feature",
            "lint_command",
            "policy_path",
        )
    }
    fields.update(role="qa", difficulty="normal", round=1, reviewers_round1=["qa"], commit="abc", pr=12)
    beads.append({"id": "t-p-1.group-qa", "status": "open", "labels": ["phase-p", "stage:qa"], "metadata": fields})
    assert _check(tmp_path, beads, reviewers=["qa"]) == []
    fields.pop("commit")
    fields.pop("pr")
    assert _check(tmp_path, beads, reviewers=["qa"]) == []
    beads[-1]["status"] = "in_progress"
    assert any("qa: commit: required" in p for p in _check(tmp_path, beads, reviewers=["qa"]))
    beads[-1]["status"] = "open"
    assert any("reviewers_round1" in p for p in _check(tmp_path, beads, reviewers=["other"]))


def test_evidence_matches_stack_and_qa_requires_pr():
    fields = {
        "branch": "feature/x",
        "worktree": "/w",
        "pr_target": "main",
        "difficulty": "normal",
        "stack_bead": "p.stack",
        "commit": "abc",
        "pr": 12,
    }
    dev = {"id": "dev", "status": "closed", "labels": ["stage:dev"], "metadata": fields}
    stack = {
        "id": "p.stack",
        "labels": ["stage:stack"],
        "metadata": {
            "trunk": "main",
            "stack_number": 1,
            "layers": [{"branch": "feature/x", "head": "abc", "pr": 12, "base": "main", "linked": True}],
        },
    }
    assert bead_models.validate_phase([dev, stack], "atm-bd-lite") == []
    fields["commit"] = "wrong"
    assert any("evidence differs" in p for p in bead_models.validate_phase([dev, stack], "atm-bd-lite"))
    qa = {
        "id": "qa",
        "status": "closed",
        "labels": ["stage:qa"],
        "metadata": {
            "branch": "b",
            "worktree": "/w",
            "pr_target": "main",
            "difficulty": "normal",
            "checked_bead": "dev",
            "round": 1,
            "reviewers_round1": ["qa"],
        },
    }
    assert any("qa: pr: required" in p for p in bead_models.validate_phase([qa], "atm-bd-lite"))


def test_ci_is_offline_on_tracked_phase_and_plan(tmp_path, monkeypatch, capsys):
    phase = tmp_path / ".atm-bd/phase-p.toml"
    phase.parent.mkdir()
    phase.write_text('root="t-phase-p"\nplan="plans/phase-p/phase-p.jsonl"\nintegration_branch="main"\nlead="lead"\n')
    plan = tmp_path / "plans/phase-p/phase-p.jsonl"
    plan.parent.mkdir(parents=True)
    plan.write_text('{"sprint":"p-1"}\n')
    monkeypatch.setattr(
        validate_plan,
        "git",
        lambda *args: ".atm-bd/phase-p.toml\0" if ".atm-bd/phase-*.toml" in args else "plans/phase-p/phase-p.jsonl\0",
    )
    monkeypatch.setattr(validate_plan.Bd, "doctor", lambda self: pytest.fail("offline CI called bd"))
    assert validate_plan.ci(tmp_path) == 0
    plan.write_text('{"sprint":"BAD"}\n')
    assert validate_plan.ci(tmp_path) == 5
    assert "phase-p.jsonl:1" in capsys.readouterr().out


def test_verify_model_errors_are_typed_and_actionable(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from atm_bd import atm, phase, plan_graph, profile
    from atm_bd.cron_errors import CommandFailure

    beads = _snapshot(tmp_path)
    beads[2]["metadata"]["sprint"] = "p-1"
    config = SimpleNamespace(
        phase="p", team="team", integration_branch="main", plugin=SimpleNamespace(profile="atm-bd-lite")
    )
    ctx = SimpleNamespace(config=config, beads_repo=tmp_path)
    monkeypatch.setattr(
        phase, "_raw", lambda _: {"root": "t-phase-p", "plan": "plan.jsonl", "plugin": {"profile": "atm-bd-lite"}}
    )
    monkeypatch.setattr(profile.Bd, "phase", lambda *_args, **_kwargs: beads)
    monkeypatch.setattr(profile.Bd, "plan_beads", lambda *_args, **_kwargs: beads)
    monkeypatch.setattr(profile.Bd, "doctor", lambda *_args: {"checks": [], "overall_ok": True})
    monkeypatch.setattr(atm, "_members", lambda *_args: [{"name": "qa"}])
    monkeypatch.setattr(plan_graph, "read_index", lambda *_args: ([{"sprint": "p-1", "depends_on": []}], []))
    assert not profile.CoreProfile().validate(ctx)
    monkeypatch.setattr(profile.Bd, "doctor", lambda *_args: {"checks": [], "overall_ok": False})
    with pytest.raises(CommandFailure, match="PHASE_BEADS_INVALID.*bd doctor.*run bd doctor"):
        profile.CoreProfile().validate(ctx)
    monkeypatch.setattr(profile.Bd, "doctor", lambda *_args: {"checks": [], "overall_ok": True})
    beads[2]["metadata"].pop("worktree")
    with pytest.raises(CommandFailure, match="PHASE_BEADS_INVALID.*t-p-1: worktree:.*rerun atm-bd verify"):
        profile.CoreProfile().validate(ctx)


def test_lite_formula_models_and_qa_lifecycle():
    phase_fields = {"phase": "p", "template": "templates/task.xml.j2", "worktree_path": "/w"}
    rows = [
        {"id": "audit", "labels": ["stage:audit"], "metadata": {**phase_fields, "base_commit": "abc"}},
        {"id": "land", "labels": ["stage:land"], "metadata": {**phase_fields, "action": "land_stack"}},
        {
            "id": "triage",
            "labels": ["stage:triage"],
            "metadata": {"template": "t", "phase": "p", "worktree": "/w", "sprint_bead": "s", "qa_bead": "q"},
        },
        {
            "id": "fixes",
            "labels": ["stage:triage"],
            "metadata": {
                **phase_fields,
                "base_commit": "abc",
                "phase_review_bead": "review",
                "findings_audit_bead": "audit",
                "hold_for_children": True,
            },
        },
    ]
    assert bead_models.validate_phase(rows, "atm-bd-lite") == []
    del rows[0]["metadata"]["base_commit"]
    assert any(
        "audit:" in issue and "base_commit" in issue for issue in bead_models.validate_phase(rows, "atm-bd-lite")
    )
    qa = {
        "id": "qa",
        "status": "closed",
        "labels": ["stage:qa"],
        "metadata": {
            "branch": "b",
            "worktree": "/w",
            "pr_target": "main",
            "difficulty": "normal",
            "checked_bead": "d",
            "round": 1,
            "reviewers_round1": ["qa"],
        },
    }
    issues = bead_models.validate_phase([qa], "atm-bd-lite")
    assert any("qa: commit: required" in issue for issue in issues)
    assert any("qa: pr: required" in issue for issue in issues)


def test_lite_stack_layer_does_not_require_linked():
    stack = {
        "id": "t-phase-p.stack",
        "labels": ["stage:stack"],
        "metadata": {
            "trunk": "main",
            "stack_number": 1,
            "layers": [{"branch": "b", "head": "abc", "pr": 1, "base": "main"}],
        },
    }
    assert bead_models.validate_phase([stack], "atm-bd-lite") == []
    assert any("linked" in issue for issue in bead_models.validate_phase([stack], "other"))
