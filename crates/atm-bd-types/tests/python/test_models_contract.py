"""Validation models and deterministic shared router contract."""

import json
from pathlib import Path

import pytest
from atm_bd.models import PhaseVars, SelfCertify
from atm_bd.models.beads import DevMetadata, FixMetadata, export_schemas, validate_phase
from atm_bd.models.route_contract import load_model, load_script
from atm_bd_types import Hook
from pydantic import ValidationError

FAMILY = {"phase": "x", "branch": "branch", "worktree": "/work", "pr_target": "develop", "difficulty": "normal"}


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
    for row in rows:
        row.setdefault("title", "test")
        row.setdefault("status", "open")
        row.setdefault("labels", [])
        row.setdefault("metadata", {}).setdefault("phase", "x")
    for row in rows[1:]:
        row["labels"].append("phase-x")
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
    assert not any("elsewhere" in message for message in errors)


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
    assert any("sum" in error for error in errors)


def test_real_lite_phase_bead_shapes_and_hyphenated_phase_ids():
    path = Path(__file__).parents[1] / "fixtures/phase-d-model-beads.json"
    rows = json.loads(path.read_text())
    assert {"stage:triage", "stage:land", "stage:audit", "stage:plan-hardening"} <= {
        label for row in rows for label in row.get("labels", [])
    }
    assert any(row["id"] == "abd-phase-d-ph-s7-c1" for row in rows)
    for row in rows:
        row.setdefault("title", "fixture")
        row.setdefault("status", "open")
        row.setdefault("metadata", {}).setdefault("phase", "d")
    assert validate_phase(rows) == []


def test_neutral_phase_and_profile_specific_models(tmp_path, monkeypatch):
    from atm_bd import cli, plugins

    root = "x-phase-p"
    common = {"title": "work", "status": "open", "metadata": {"phase": "p"}}
    rows = [
        {**common, "id": root, "labels": ["phase-p"]},
        {
            **common,
            "id": root + ".dev",
            "labels": ["phase-p", "stage:dev"],
            "metadata": {"phase": "p", "line_budget": -2},
        },
        {**common, "id": root + ".extra", "labels": ["phase-p", "stage:other"]},
        {"id": root + ".finding", "title": "finding", "status": "open", "labels": ["stage:finding"], "metadata": {}},
        {"id": "x-phase-c.old", "status": "closed"},
        {"id": "not-under-root", "status": "open"},
    ]
    assert validate_phase(rows, root=root) == []
    rows[1]["metadata"]["phase"] = "wrong"
    assert any("metadata.phase must match" in e for e in validate_phase(rows, root=root))
    rows[1]["metadata"]["phase"] = None
    assert any("metadata.phase must match" in e for e in validate_phase(rows, root=root))
    rows[1]["metadata"]["phase"] = "p"
    profile = tmp_path / "fixture"
    scripts = profile / "skills" / "fixture" / "scripts"
    scripts.mkdir(parents=True)
    (profile / "profile.toml").write_text('[bead_models]\n"stage:dev" = "custom_bead:Dev"\n')
    (scripts / "custom_bead.py").write_text(
        "from atm_bd.models.beads import Bead\nclass Dev(Bead):\n    required_for_profile: str\n"
    )
    monkeypatch.setattr(plugins, "registry", lambda: {"fixture": profile})
    with pytest.raises(Exception, match="required_for_profile"):
        cli._validate_bead_models(rows, root=root, profile="fixture")
    rows[1]["required_for_profile"] = "present"
    assert cli._validate_bead_models(rows, root=root, profile="fixture") == []


def test_profile_models_with_same_module_name_are_isolated(tmp_path, monkeypatch):
    from atm_bd import cli, plugins

    roots = {}
    for name in ("alpha", "beta"):
        assets = tmp_path / name
        scripts = assets / "skills" / name / "scripts"
        package = scripts / "shared_models"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text("")
        (package / "beads.py").write_text(f"from atm_bd.models.beads import Bead\nclass Work(Bead):\n    {name}: str\n")
        (assets / "profile.toml").write_text('[bead_models]\n"stage:dev" = "shared_models.beads:Work"\n')
        roots[name] = assets
    monkeypatch.setattr(plugins, "registry", lambda: roots)
    bead = {
        "id": "x-phase-p.1",
        "title": "work",
        "status": "open",
        "labels": ["stage:dev"],
        "metadata": {"phase": "p", "line_budget": 0},
    }
    for name in ("alpha", "beta", "alpha"):
        assert cli._validate_bead_models([{**bead, name: "present"}], root="x-phase-p", profile=name) == []
