"""Tests for the signed shared model contract and the existing route contract."""

import json
from pathlib import Path

import pytest
from atm_bd.models import Bead, Branch, Finding, PhaseVars, Review, Root, SelfCertify, Sprint, Stack, Work
from atm_bd.models.beads import problems, validate_phase
from atm_bd.models.route_contract import load_model, load_script
from atm_bd_types import Hook
from pydantic import ValidationError


def test_only_id_is_required():
    assert Bead.model_validate({"id": "x"}).id == "x"
    for group in (Branch, Work, Sprint, Review, Finding, Root, Stack):
        group.model_validate({})


def test_missing_id_is_refused():
    with pytest.raises(ValidationError, match="id"):
        Bead.model_validate({})
    assert "provide the bead id" in problems({}, Bead)[0]


@pytest.mark.parametrize("difficulty", ["medium", "easy", "other"])
def test_out_of_set_value_is_refused(difficulty):
    with pytest.raises(ValidationError, match="difficulty"):
        Bead.model_validate({"id": "x", "metadata": {"difficulty": difficulty}})


def test_unknown_key_is_kept():
    bead = Bead.model_validate({"id": "x", "future_key": "retained"})
    assert bead.model_dump()["future_key"] == "retained"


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


def test_closed_child_is_not_validated():
    rows = [
        {"id": "abc-phase-a", "status": "open"},
        {"id": "abc-phase-a.1", "parent": "abc-phase-a", "status": "closed", "metadata": {"difficulty": "medium"}},
    ]
    assert validate_phase(rows, root="abc-phase-a") == []


def test_profile_module_isolation_restores_modules_on_failure(tmp_path):
    import importlib
    import sys

    from atm_bd.models.route_contract import profile_modules

    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    (first / "r8_collision.py").write_text("value = 'first'\n")
    (second / "r8_collision.py").write_text("value = 'second'\n")
    try:
        with profile_modules(first, ["r8_collision:Model"]):
            original = importlib.import_module("r8_collision")
        with pytest.raises(RuntimeError), profile_modules(second, ["r8_collision:Model"]):
            assert importlib.import_module("r8_collision").value == "second"
            raise RuntimeError("controlled failure")
        assert sys.modules["r8_collision"] is original
    finally:
        sys.modules.pop("r8_collision", None)


def test_phase_selection_warns_on_nonprefixed_and_refuses_missing_id(capsys):
    root = {"id": "atm-phase-bv"}
    child = {"id": "atm-bv-1", "parent": root["id"], "labels": ["phase-bv"]}
    selected = {"id": "atm-phase-bv.1", "parent": root["id"]}
    issues = validate_phase([root, child, selected, {}], root=root["id"])
    assert any("provide the bead id" in issue for issue in issues)
    output = capsys.readouterr()
    assert "Selected 1 non-root beads" in output.out
    assert "atm-bv-1" in output.err and "re-pour" in output.err


def test_phase_selection_refuses_zero_nonroot(capsys):
    root = {"id": "atm-phase-bv"}
    orphan = {"id": "atm-bv-1", "parent": root["id"], "labels": ["phase-bv"]}
    issues = validate_phase([root, orphan], root=root["id"])
    assert any("no non-root beads selected" in issue and "re-pour" in issue for issue in issues)
    assert "atm-bv-1" in capsys.readouterr().err


def test_additive_phase_globs_select_orchestration_ids_without_changing_compliant(capsys):
    root = {"id": "atm-phase-bv"}
    compliant = {"id": "atm-phase-bv.1", "labels": ["phase-bv"]}
    other = {"id": "atm-bv-1", "labels": ["phase-bv"]}
    patterns = ["atm-phase-{phase}*", "atm-{phase}-*"]
    assert validate_phase([root, compliant], root=root["id"], phase="bv") == []
    no_match = capsys.readouterr()
    assert validate_phase([root, compliant], root=root["id"], match=patterns, phase="bv") == []
    assert capsys.readouterr() == no_match
    assert validate_phase([root, compliant, other], root=root["id"], match=patterns, phase="bv") == []
    result = capsys.readouterr()
    assert "Selected 2 non-root beads" in result.out and not result.err


@pytest.mark.parametrize("metadata,invalid", [({"phase": "bw"}, True), ({"phase": "bv"}, False), ({}, False)])
def test_match_selected_bead_phase_must_match(metadata, invalid):
    rows = [{"id": "atm-phase-bv"}, {"id": "atm-bv-1.x", "metadata": metadata}]
    issues = validate_phase(rows, root="atm-phase-bv", match=["atm-{phase}-*"], phase="bv")
    assert bool(issues) is invalid
    if invalid:
        assert "metadata.phase must be bv" in issues[0] and "correct the bead phase" in issues[0]
