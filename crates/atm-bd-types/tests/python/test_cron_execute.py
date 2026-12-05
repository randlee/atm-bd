"""Deterministic cron action delivery and gate-hold deduplication tests."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from atm_bd.cron_execute import acknowledge_outputs, execute
from atm_bd_types import Assign, AssignVars, ErrorId, Hook, Notify, Report


def test_gate_hold_is_output_every_tick_without_state(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ATM_IDENTITY", "lead")
    monkeypatch.setattr(subprocess, "run", lambda *_a, **_kw: pytest.fail("self-send is forbidden"))
    gate = Report("dispatch-gate:dev:1", "lead", "dev", "lite: Problem: wave-2 blocked due to missing branch")
    state = tmp_path / "state"
    for _ in range(2):
        result = execute([gate], tmp_path, tmp_path, state, "lead", "team")
        assert result[0].output == {
            "kind": "error",
            "body": "[lead] (dev) lite: Problem: wave-2 blocked due to missing branch",
        }
        acknowledge_outputs(result, state)
    assert not state.exists()


def test_assignment_is_retried_after_reply_is_built(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(subprocess, "run", lambda *_a, **_kw: pytest.fail("assignment spawned a subprocess"))
    template = tmp_path / "templates/dev.xml.j2"
    template.parent.mkdir()
    template.write_text("task {{ task_id }}")
    action = Assign("assign:one", "dev", "one", "templates/dev.xml.j2", AssignVars("one", "lite", "lite", None))
    state = tmp_path / "state"
    first = execute([action], tmp_path, tmp_path, state, "lead", "team")
    assert first[0].kind == "ACTION"
    assert execute([action], tmp_path, tmp_path, state, "lead", "team")[0].kind == "ACTION"
    acknowledge_outputs(first, state)
    assert execute([action], tmp_path, tmp_path, state, "lead", "team")[0].kind == "ACTION"
    execute([], tmp_path, tmp_path, state, "lead", "team")
    assert execute([action], tmp_path, tmp_path, state, "lead", "team")[0].kind == "ACTION"


def test_failed_action_does_not_block_other_actions_or_future_ticks(monkeypatch, tmp_path: Path) -> None:
    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs["input"]))
        code = int(args[1:3] == ["send", "dev@team"])
        return subprocess.CompletedProcess(args, code, "", "offline" if code else "")

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setenv("ATM_IDENTITY", "lead")
    bad = Notify("dev", ["bad"])
    gate = Report("dispatch-gate:dev:1", "lead", "dev", "Problem: wave-2 blocked due to missing branch")
    for tick in range(5):
        good = Report(f"good:{tick}", "info", None, "good")
        outcomes = execute([bad, good, gate], tmp_path, tmp_path, tmp_path / "state", "lead", "team")
        assert [outcome.kind for outcome in outcomes] == ["FAILED", "OUTPUT", "OUTPUT"]
        assert outcomes[0].refusal.id == ErrorId.ATM_UNAVAILABLE
        if tick < 3:
            assert outcomes[0].refusal.message(Hook.START) == (
                "ATM_UNAVAILABLE: ATM is unavailable (offline). Check that the ATM CLI and daemon are available, then retry."
            )
    assert sum(args[1:3] == ["send", "dev@team"] for args, _ in calls) == 3
    assert len(calls) == 3


def test_delivery_preserves_reported_error_id_after_retry_limit(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        subprocess, "run", lambda args, **_kwargs: subprocess.CompletedProcess(args, 1, "", "BEAD_NOT_READY: blocked")
    )
    action = Notify("dev", ["bad"])
    for _ in range(4):
        outcome = execute([action], tmp_path, tmp_path, tmp_path / "state", "lead", "team")[0]
        assert outcome.refusal.id == ErrorId.BEAD_NOT_READY


def test_ci_read_failure_report_is_output_each_tick_without_state(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ATM_IDENTITY", "lead")
    monkeypatch.setattr(subprocess, "run", lambda *_a, **_kw: pytest.fail("self-send is forbidden"))
    action = Report("cron:ci-read", "provider", None, "GIT_UNAVAILABLE: provider offline")
    state = tmp_path / "state"
    for _ in range(3):
        result = execute([action], tmp_path, tmp_path, state, "lead", "team")
        assert result[0].output == {"kind": "error", "body": "[provider] GIT_UNAVAILABLE: provider offline"}
        acknowledge_outputs(result, state)
    assert not state.exists()


def test_regular_report_acknowledged_after_reply_is_built(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ATM_IDENTITY", "lead")
    report = Report("regular", "info", None, "done")
    state = tmp_path / "state"
    result = execute([report], tmp_path, tmp_path, state, "lead", "team")
    assert result[0].output == {"kind": "message", "body": "[info] done"}
    assert not state.exists()
    acknowledge_outputs(result, state)
    assert execute([report], tmp_path, tmp_path, state, "lead", "team") == []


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


def test_notice_to_caller_uses_output_and_is_deduplicated(monkeypatch, tmp_path: Path) -> None:
    from atm_bd_types import Notify

    monkeypatch.setenv("ATM_IDENTITY", "lead@team")
    monkeypatch.setattr(subprocess, "run", lambda *_a, **_kw: pytest.fail("self-send"))
    state = tmp_path / "state"
    action = Notify("lead", ["one", "two"])
    outcomes = execute([action], tmp_path, tmp_path, state, "lead", "team")
    assert outcomes[0].output == {"kind": "message", "body": "one\ntwo"}
    acknowledge_outputs(outcomes, state)
    assert execute([action], tmp_path, tmp_path, state, "lead", "team") == []


def test_gate_output_ignores_legacy_retry_limit(monkeypatch, tmp_path: Path) -> None:
    import json

    monkeypatch.setenv("ATM_IDENTITY", "lead")
    state = tmp_path / "state"
    state.mkdir()
    key = "dispatch-gate:dev:1"
    (state / "executed.json").write_text(
        json.dumps(
            {
                "sent": [],
                "failures": {key: {"attempts": 3, "error": "ATM_UNAVAILABLE", "message": "old self-send failure"}},
            }
        )
    )
    report = Report(key, "lead", "dev", "Problem: wave-1 blocked due to dirty")
    for _ in range(2):
        result = execute([report], tmp_path, tmp_path, state, "lead", "team")
        assert result[0].kind == "OUTPUT"
        assert "wave-1 blocked" in result[0].output["body"]
        acknowledge_outputs(result, state)


def test_action_limit_defers_remaining_assignments(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(subprocess, "run", lambda *_a, **_kw: pytest.fail("assignment subprocess"))
    template = tmp_path / "template.j2"
    template.write_text("task")
    actions = [
        Assign(f"assign:{n}", "dev", f"task-{n}", "template.j2", AssignVars(f"task-{n}", "lite", "lite", None))
        for n in range(33)
    ]
    state = tmp_path / "state"
    first = execute(actions, tmp_path, tmp_path, state, "lead", "team")
    assert len(first) == 32 and all(outcome.kind == "ACTION" for outcome in first)
    acknowledge_outputs(first, state)
    second = execute(actions, tmp_path, tmp_path, state, "lead", "team")
    assert len(second) == 32 and second[0].action.bead_id == "task-0"


def test_qa_action_carries_review_variables_and_template_source(monkeypatch, tmp_path: Path) -> None:
    from atm_bd_types import ReviewTarget

    monkeypatch.setenv("HOME", str(tmp_path))
    template = tmp_path / "qa.xml.j2"
    template.write_text("review {{ pr_number }}")
    sha = "0123456789abcdef0123456789abcdef01234567"
    review = ReviewTarget("owner/repo", 12, "feature", sha)
    action = Assign("qa", "qa-agent", "qa-1", "qa.xml.j2", AssignVars("qa-1", "lite", "lite", review))
    outcome = execute([action], tmp_path, tmp_path, tmp_path / "state", "lead", "team")[0]
    assert outcome.atm_action["as"] == "lead"
    request = outcome.atm_action["request"]
    assert request["to"] == {"agent": "qa-agent"}
    source = request["message_source"]["Template"]
    assert source["raw_file_bytes"] == list(template.read_bytes())
    assert source["var_file_values"] == {
        "task_id": "qa-1",
        "phase": "lite",
        "profile": "lite",
        "repo": "owner/repo",
        "pr_number": 12,
        "branch": "feature",
        "commit": sha,
    }
