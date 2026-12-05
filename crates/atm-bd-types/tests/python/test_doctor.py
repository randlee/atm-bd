"""ATM 1.7.1 doctor contract and profile finding translation."""

import json
from pathlib import Path
from types import SimpleNamespace

from atm_bd import doctor

REQUEST = '{"schema_version":"1.1.0","hook":"doctor","team":"atm-dev","phase":"bj","custom":{"goal":"ship"}}'


def test_doctor_maps_only_profile_findings(monkeypatch, tmp_path: Path) -> None:
    config = SimpleNamespace(
        team="atm-dev",
        phase="bj",
        phase_lead="alice",
        plugin=SimpleNamespace(profile=SimpleNamespace(package="plugin"), settings={}),
    )
    monkeypatch.setattr(doctor, "load_phase_config", lambda _: config)

    def unexpected_roster_read(*_, **__):
        raise AssertionError("doctor must not read the roster")

    monkeypatch.setattr(
        "atm_bd.atm.read_team_roles",
        unexpected_roster_read,
    )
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
