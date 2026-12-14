"""ATM 1.7.1 doctor contract and profile finding translation."""

import json

from atm_bd.hook_protocol import answer_doctor

REQUEST = '{"schema_version":"1.1.0","hook":"doctor","team":"atm-dev","phase":"bj","custom":{"goal":"ship"}}'


def test_answer_doctor_handles_json_and_mapping() -> None:
    expected = {"success": True, "message": "ok", "findings": []}
    assert answer_doctor(REQUEST) == expected
    assert answer_doctor(json.loads(REQUEST)) == expected


def test_answer_doctor_does_not_read_phase_or_bd_state() -> None:
    request = {"hook": "doctor", "phase": "missing-phase", "team": "atm-dev"}
    assert answer_doctor(request) == {"success": True, "message": "ok", "findings": []}


def test_answer_doctor_ignores_other_and_invalid_requests() -> None:
    assert answer_doctor('{"hook":"task.start"}') is None
    assert answer_doctor("not json") is None
