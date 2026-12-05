"""ATM 1.7.1 doctor contract and profile finding translation."""

import json
from pathlib import Path
from types import SimpleNamespace

from atm_bd import doctor
from atm_bd_types import ErrorId, Refusal

REQUEST = '{"schema_version":"1.1.0","hook":"doctor","team":"atm-dev","phase":"bj","custom":{"goal":"ship"}}'


def test_doctor_maps_only_profile_findings(monkeypatch, tmp_path: Path) -> None:
    config = SimpleNamespace(
        team="atm-dev",
        phase="bj",
        phase_lead="alice",
        plugin=SimpleNamespace(profile=SimpleNamespace(package="plugin"), settings={}),
    )
    monkeypatch.setattr(doctor, "load_phase_config", lambda _: config)
    monkeypatch.setattr("atm_bd.atm.validate_phase_lead", lambda *_: None)
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_, **__: {"alice": "lead"})
    findings = [SimpleNamespace(id="bd-1", blocking=True), SimpleNamespace(id="bd-2", blocking=False)]
    profile = SimpleNamespace(validate=lambda _: findings)
    monkeypatch.setattr("atm_bd.cli._load_profile", lambda *_: SimpleNamespace(profile=profile, context=object()))
    reply = doctor.doctor_reply(REQUEST, tmp_path)
    assert reply == {
        "success": False,
        "message": "ok",
        "findings": [
            {"severity": "error", "code": "bd-1", "message": "Finding bd-1"},
            {"severity": "warning", "code": "bd-2", "message": "Finding bd-2"},
        ],
    }
    assert doctor.doctor_reply(json.dumps({"hook": "task.start"}), tmp_path) is None


def test_doctor_reports_full_nonblocking_planned_holder_warnings(monkeypatch, tmp_path: Path) -> None:
    config = SimpleNamespace(
        team="atm-dev",
        phase="bj",
        phase_lead="alice",
        plugin=SimpleNamespace(profile=SimpleNamespace(package="atm_bd_lite"), settings={"architect": "bea"}),
    )
    profile = SimpleNamespace(validate=lambda _: [])
    identities = []

    def read_roster(*_, identity=None, **__):
        identities.append(identity)
        return {"alice": "dev"}

    monkeypatch.setattr(doctor, "load_phase_config", lambda _: config)
    monkeypatch.setattr("atm_bd.cli._load_profile", lambda *_: SimpleNamespace(profile=profile, context=object()))
    monkeypatch.setattr("atm_bd.plugins.role_table", lambda *_: {})
    monkeypatch.setattr("atm_bd.atm.read_team_roles", read_roster)
    monkeypatch.delenv("ATM_IDENTITY", raising=False)

    reply = doctor.doctor_reply(REQUEST, tmp_path)

    assert identities == ["alice"]

    assert reply == {
        "success": True,
        "message": "ok",
        "findings": [
            {
                "severity": "warning",
                "code": "ROSTER_ROLE_HOLDER_MISSING: planned architect bea is not a member of team atm-dev. "
                "Add bea to the team or update the planned architect.",
                "message": "Finding ROSTER_ROLE_HOLDER_MISSING: planned architect bea is not a member "
                "of team atm-dev. Add bea to the team or update the planned architect.",
            },
            {
                "severity": "warning",
                "code": "ROSTER_ROLE_MISMATCH: planned lead alice has agent_type dev. "
                "Set alice's agent_type to lead or update the planned lead.",
                "message": "Finding ROSTER_ROLE_MISMATCH: planned lead alice has agent_type dev. "
                "Set alice's agent_type to lead or update the planned lead.",
            },
        ],
    }


def test_doctor_roster_read_failure_is_one_nonblocking_warning(monkeypatch, tmp_path: Path) -> None:
    config = SimpleNamespace(
        team="atm-dev",
        phase="bj",
        phase_lead="alice",
        plugin=SimpleNamespace(profile=SimpleNamespace(package="atm_bd_lite"), settings={}),
    )
    profile = SimpleNamespace(validate=lambda _: [])
    monkeypatch.setattr(doctor, "load_phase_config", lambda _: config)
    monkeypatch.setattr("atm_bd.cli._load_profile", lambda *_: SimpleNamespace(profile=profile, context=object()))
    monkeypatch.setattr("atm_bd.plugins.role_table", lambda *_: {})
    monkeypatch.setattr(
        "atm_bd.atm.read_team_roles",
        lambda *_, **__: Refusal(ErrorId.ATM_UNAVAILABLE, reason="daemon unavailable"),
    )

    reply = doctor.doctor_reply(REQUEST, tmp_path)

    assert reply == {
        "success": True,
        "message": "ok",
        "findings": [
            {
                "severity": "warning",
                "code": "roster check skipped: ATM_UNAVAILABLE: reason=daemon unavailable",
                "message": "Finding roster check skipped: ATM_UNAVAILABLE: reason=daemon unavailable",
            }
        ],
    }
