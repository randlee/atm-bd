"""Validation models and deterministic shared router contract."""

import json
from pathlib import Path

import pytest
from atm_bd.models import PhaseVars, SelfCertify
from atm_bd.models.beads import DevMetadata, FixMetadata, export_schemas, validate_phase
from atm_bd.models.route_contract import load_model, load_script
from atm_bd_types import Hook
from pydantic import ValidationError

FAMILY = {"branch": "branch", "worktree": "/work", "pr_target": "develop", "difficulty": "normal"}


def phase_rows():
    root = {"id": "p-phase-x", "metadata": {"integration_branch": "develop"}}
    sprint = {
        "id": "p-phase-x.1",
        "parent": root["id"],
        "labels": ["stage:sprint"],
        "description": "## Deliverables\n1. one",
        "acceptance_criteria": "done",
        "metadata": {**FAMILY, "requirements": ["NONE"], "adrs": ["NONE"], "line_budget": 2},
    }
    dev = {
        "id": "p-phase-x.1.dev",
        "parent": sprint["id"],
        "labels": ["stage:dev"],
        "metadata": {**FAMILY, "line_budget": 2},
    }
    fix = {
        "id": "p-phase-x.1.fix",
        "parent": sprint["id"],
        "labels": ["stage:fix"],
        "metadata": {
            **FAMILY,
            "line_budget": -1,
            "finding_ref": "f1",
            "severity": "important",
            "reviewer": "qa",
            "found_at_commit": "abc",
        },
    }
    qa = {
        "id": "p-phase-x.1.qa",
        "parent": sprint["id"],
        "labels": ["stage:qa"],
        "metadata": {**FAMILY, "checked_bead": dev["id"], "round": 1, "reviewers_round1": ["qa"]},
    }
    finding = {
        "id": "p-phase-x.1.finding",
        "parent": sprint["id"],
        "labels": ["stage:finding"],
        "metadata": {"severity": "minor", "reviewer": "qa", "found_at_commit": "abc"},
    }
    stack = {
        "id": "p-phase-x.stack",
        "parent": root["id"],
        "labels": ["stage:stack"],
        "metadata": {"trunk": "develop", "stack_number": None, "layers": []},
    }
    gate = {"id": "p-phase-x.gate", "parent": root["id"], "issue_type": "gate"}
    rows = [root, sprint, dev, fix, qa, finding, stack, gate]
    for row in rows[1:]:
        row.setdefault("labels", []).append("phase-x")
    return rows


def test_lite_bead_kinds_and_signed_budget():
    assert validate_phase(phase_rows()) == []
    for cls in (DevMetadata, FixMetadata):
        with pytest.raises(ValidationError, match="line_budget"):
            cls.model_validate(FAMILY)
    metadata = DevMetadata.model_validate({**FAMILY, "line_budget": -2})
    with pytest.raises(ValidationError, match="frozen"):
        metadata.line_budget = 4


def test_sprint_sum_and_all_descendant_ids():
    rows = phase_rows()
    rows[1]["metadata"]["line_budget"] = 0
    assert any("sum" in message for message in validate_phase(rows))
    rows = phase_rows()
    rows[2]["id"] = "elsewhere"
    rows[4]["parent"] = "elsewhere"
    rows[4]["id"] = "also-elsewhere"
    errors = validate_phase(rows)
    assert any("elsewhere: id must start" in message and "re-pour" in message for message in errors)
    assert any("also-elsewhere: id must start" in message and "re-pour" in message for message in errors)


def test_models_export_matches_snapshot(tmp_path):
    export_schemas(tmp_path)
    snapshot = Path(__file__).parents[1] / "fixtures/schemas"
    assert {p.name for p in tmp_path.iterdir()} == {p.name for p in snapshot.iterdir()}
    for path in tmp_path.iterdir():
        assert path.read_bytes() == (snapshot / path.name).read_bytes()


def test_route_contract_loaders_and_double(tmp_path):
    import route_double

    assert load_model("route_double:SampleVars") is route_double.SampleVars
    assert PhaseVars(phase="x").ids() == []
    script = load_script(Path(route_double.__file__))
    assert (
        json.loads(
            script(route_double.REQUEST, route_double.SampleVars(phase="x", finding="f"), route_double.BEADS).to_json(
                Hook.TASK_CLOSE
            )
        )["result"]
        == "not-applicable"
    )
    missing = tmp_path / "missing.py"
    missing.write_text("value = 1\n")
    with pytest.raises(TypeError, match="must define run"):
        load_script(missing)


def test_phase_and_self_certification_validation():
    with pytest.raises(ValidationError, match="phase"):
        PhaseVars.model_validate({})
    proof = {
        "bead": "p-phase-x.1",
        "bd_state": "closed",
        "commit": "a" * 40,
        "pr": 42,
        "reason": "timeout",
        "at": "2026-12-17T01:00:00Z",
    }
    assert PhaseVars(phase="x", self_certify=SelfCertify(**proof)).self_certify is not None
    with pytest.raises(ValidationError):
        PhaseVars.model_validate({"phase": "x", "self_certify": {**proof, "commit": "bad"}})


@pytest.mark.parametrize("bad", ["999", 999.0])
def test_non_integer_child_budget_refuses_and_cannot_disable_sum(bad):
    rows = phase_rows()
    rows[2]["metadata"]["line_budget"] = bad
    errors = validate_phase(rows)
    assert any("line_budget" in error and "integer" in error for error in errors)
    assert any("sum" in error for error in errors)


@pytest.mark.parametrize("bad", ["1", 1.0])
def test_non_integer_sprint_budget_refuses_and_cannot_disable_sum(bad):
    rows = phase_rows()
    rows[1]["metadata"]["line_budget"] = bad
    errors = validate_phase(rows)
    assert any("line_budget" in error and "integer" in error for error in errors)
    assert any("sum" in error for error in errors)


def test_real_lite_phase_bead_shapes_and_hyphenated_phase_ids():
    path = Path(__file__).parents[1] / "fixtures/phase-d-model-beads.json"
    rows = json.loads(path.read_text())
    assert {"stage:triage", "stage:land", "stage:audit", "stage:plan-hardening"} <= {
        label for row in rows for label in row.get("labels", [])
    }
    assert any(row["id"] == "abd-phase-d-ph-s7-c1" for row in rows)
    assert validate_phase(rows) == []


def test_requested_phase_scope_ignores_sibling_and_outside_beads():
    rows = phase_rows()
    rows.extend(
        [
            {"id": "p-phase-y.old", "status": "closed", "labels": ["stage:dev"], "metadata": {}},
            {"id": "outside", "status": "open", "labels": ["stage:dev"], "metadata": {}},
            {
                "id": "p-phase-x.1.extra",
                "status": "open",
                "labels": ["stage:finding"],
                "metadata": {"severity": "minor", "reviewer": "reviewer", "found_at_commit": "abc"},
            },
        ]
    )
    assert validate_phase(rows, root="p-phase-x") == []
