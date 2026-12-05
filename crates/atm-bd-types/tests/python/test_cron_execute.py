"""Deterministic cron action delivery and gate-hold deduplication tests."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from atm_bd.cron_execute import execute
from atm_bd_types import Assign, AssignVars, ErrorId, Hook, Report


def test_gate_hold_is_sent_every_tick_without_state(monkeypatch, tmp_path: Path) -> None:
    calls = []
    monkeypatch.setattr(
        subprocess, "run", lambda args, **kw: calls.append((args, kw["input"])) or subprocess.CompletedProcess(args, 0)
    )
    gate = Report("dispatch-gate:dev:1", "lead", "dev", "lite: Problem: wave-2 blocked due to missing branch")
    state = tmp_path / "state"
    execute([gate], tmp_path, tmp_path, state, "lead", "team")
    execute([gate], tmp_path, tmp_path, state, "lead", "team")
    assert len(calls) == 2
    assert all(call[0][2] == "lead@team" for call in calls)
    assert not state.exists()


def test_only_successful_actions_are_deduplicated(monkeypatch, tmp_path: Path) -> None:
    calls = []
    outcomes = iter([1, 0, 0])

    def run(args, **kwargs):
        calls.append(args)
        code = next(outcomes)
        return subprocess.CompletedProcess(args, code, "", "failure" if code else "")

    monkeypatch.setattr(subprocess, "run", run)
    action = Assign("assign:one", "dev", "one", "templates/dev.xml.j2", AssignVars("one", "lite", "lite", None))
    state = tmp_path / "state"
    assert execute([action], tmp_path, tmp_path, state, "lead", "team")[0].kind == "FAILED"
    execute([action], tmp_path, tmp_path, state, "lead", "team")
    execute([action], tmp_path, tmp_path, state, "lead", "team")
    assert len(calls) == 2
    execute([], tmp_path, tmp_path, state, "lead", "team")
    execute([action], tmp_path, tmp_path, state, "lead", "team")
    assert len(calls) == 3


def test_failed_action_does_not_block_other_actions_or_future_ticks(monkeypatch, tmp_path: Path) -> None:
    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs["input"]))
        code = int(args[1:3] == ["task", "assign"])
        return subprocess.CompletedProcess(args, code, "", "offline" if code else "")

    monkeypatch.setattr(subprocess, "run", run)
    bad = Assign("bad", "dev", "one", "templates/dev.xml.j2", AssignVars("one", "lite", "lite", None))
    gate = Report("dispatch-gate:dev:1", "lead", "dev", "Problem: wave-2 blocked due to missing branch")
    for tick in range(5):
        good = Report(f"good:{tick}", "info", None, "good")
        outcomes = execute([bad, good, gate], tmp_path, tmp_path, tmp_path / "state", "lead", "team")
        assert [outcome.kind for outcome in outcomes] == ["FAILED", "SENT", "SENT"]
        assert outcomes[0].refusal.id == ErrorId.ATM_UNAVAILABLE
        if tick < 3:
            assert outcomes[0].refusal.message(Hook.START) == (
                "ATM_UNAVAILABLE: ATM is unavailable (offline). Check that the ATM CLI and daemon are available, then retry."
            )
    assert sum(args[1:3] == ["task", "assign"] for args, _ in calls) == 3
    assert sum("good" in body for _, body in calls) == 5
    assert sum("Problem: wave-2" in body for _, body in calls) == 5


def test_delivery_preserves_reported_error_id_after_retry_limit(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        subprocess, "run", lambda args, **_kwargs: subprocess.CompletedProcess(args, 1, "", "BEAD_NOT_READY: blocked")
    )
    action = Assign("bad", "dev", "one", "templates/dev.xml.j2", AssignVars("one", "lite", "lite", None))
    for _ in range(4):
        outcome = execute([action], tmp_path, tmp_path, tmp_path / "state", "lead", "team")[0]
        assert outcome.refusal.id == ErrorId.BEAD_NOT_READY


def test_ci_read_failure_report_is_sent_each_tick_without_state(monkeypatch, tmp_path: Path) -> None:
    calls = []
    monkeypatch.setattr(
        subprocess, "run", lambda args, **kw: calls.append(kw["input"]) or subprocess.CompletedProcess(args, 0)
    )
    action = Report("cron:ci-read", "provider", None, "GIT_UNAVAILABLE: provider offline")
    state = tmp_path / "state"
    for _ in range(3):
        assert execute([action], tmp_path, tmp_path, state, "lead", "team")[0].kind == "SENT"
    assert len(calls) == 3
    assert not state.exists()


def test_corrupt_executed_state_has_typed_repair_remedy(tmp_path: Path) -> None:
    import pytest
    from atm_bd.cron_errors import CronFailure

    state = tmp_path / "state"
    state.mkdir()
    path = state / "executed.json"
    path.write_text("{broken")
    with pytest.raises(CronFailure) as caught:
        execute([], tmp_path, tmp_path, state, "lead", "team")
    assert caught.value.refusal.id == ErrorId.PHASE_UNREADABLE
    assert f"repair or delete {path}, then retry." in str(caught.value)


def test_send_uses_request_caller_without_as_override(monkeypatch, tmp_path: Path) -> None:
    calls = []
    monkeypatch.setenv("ATM_IDENTITY", "creator")
    monkeypatch.setattr(
        subprocess, "run", lambda args, **kw: calls.append((args, kw["env"])) or subprocess.CompletedProcess(args, 0)
    )
    action = Report("cron:ci-read", "provider", None, "problem")
    execute([action], tmp_path, tmp_path, tmp_path / "state", "lead", "team")
    assert calls[0][1]["ATM_IDENTITY"] == "creator"
    assert "--as" not in calls[0][0]


def test_corrupt_reported_keys_has_typed_repair_remedy(tmp_path: Path) -> None:
    from atm_bd.cron_errors import CronFailure

    state = tmp_path / "state"
    state.mkdir()
    path = state / "reported-keys.json"
    path.write_text("{broken")
    with pytest.raises(CronFailure) as caught:
        execute([], tmp_path, tmp_path, state, "lead", "team")
    assert caught.value.refusal.id == ErrorId.PHASE_UNREADABLE
    assert f"repair or delete {path}, then retry." in str(caught.value)
