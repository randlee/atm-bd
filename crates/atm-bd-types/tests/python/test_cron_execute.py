"""Deterministic cron action delivery and gate-hold deduplication tests."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from atm_bd.cron_execute import acknowledge_outputs, execute
from atm_bd_types import Assign, AssignVars, ErrorId, Report


def test_regular_report_acknowledged_after_reply_is_built(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ATM_IDENTITY", "lead")
    report = Report("regular", "info", None, "done")
    state = tmp_path / "state"
    result = execute([report], tmp_path, tmp_path, state, "lead", "team")
    assert result[0].output == {"kind": "message", "body": "[info] done"}
    assert not state.exists()
    acknowledge_outputs(result, state)
    assert execute([report], tmp_path, tmp_path, state, "lead", "team") == []


def test_report_always_uses_cron_output(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ATM_IDENTITY", "creator")
    monkeypatch.setattr(subprocess, "run", lambda *_a, **_kw: pytest.fail("report attempted atm send"))
    action = Report("cron:params:a", "provider", None, "problem")
    outcome = execute([action], tmp_path, tmp_path, tmp_path / "state", "lead", "team")[0]
    assert outcome.output == {"kind": "message", "body": "[provider] problem"}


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


def test_action_limit_defers_remaining_assignments(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(subprocess, "run", lambda *_a, **_kw: pytest.fail("assignment subprocess"))
    template = tmp_path / "template.j2"
    template.write_text("task")
    actions = [
        Assign(
            f"assign:{n}",
            "dev",
            f"task-{n}",
            "template.j2",
            AssignVars(f"task-{n}", "lite", "lite", None, "/tmp/work", "abc123"),
        )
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
    action = Assign(
        "qa",
        "qa-agent",
        "qa-1",
        "qa.xml.j2",
        AssignVars("qa-1", "lite", "lite", review, "/tmp/work", "abc123"),
    )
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
        "phase_lead": "lead",
        "worktree_path": "/tmp/work",
        "base_commit": "abc123",
        "repo": "owner/repo",
        "pr_number": 12,
        "branch": "feature",
        "commit": sha,
    }


def test_template_source_is_atms_template_message_source_for_a_file_and_its_vars(tmp_path: Path) -> None:
    import atm_bd

    (tmp_path / "skill").mkdir()
    template = tmp_path / "skill" / "close.md.j2"
    template.write_bytes(b"done {{ sha }}")
    values = {"sha": "abc", "n": 1}
    source = atm_bd.template_source(tmp_path / "skill" / ".." / "skill" / "close.md.j2", values)
    assert source == {
        "canonical_template_path": str(template.resolve()),
        "canonical_template_root": str(template.resolve().parent),
        "raw_file_bytes": list(b"done {{ sha }}"),
        "input_defaults": {},
        "var_file_values": {"sha": "abc", "n": 1},
        "explicit_values": {},
        "environment_values": {},
    }
    assert source["var_file_values"] is not values  # a copy: later changes to the caller's vars do not leak in
    with pytest.raises(FileNotFoundError):
        atm_bd.template_source(tmp_path / "missing.j2", {})


def test_the_dev_template_is_recognised_by_its_resolved_name(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "dev.xml.j2").write_text("dev")
    (tmp_path / "alias.j2").symlink_to(tmp_path / "dev.xml.j2")
    action = Assign(
        "dev", "dev-agent", "d-1", "alias.j2", AssignVars("d-1", "lite", "lite", None, "/tmp/work", "abc123")
    )
    outcome = execute([action], tmp_path, tmp_path, tmp_path / "state", "lead", "team")[0]
    assert outcome.atm_action is not None
    source = outcome.atm_action["request"]["message_source"]["Template"]
    assert source["canonical_template_path"] == str((tmp_path / "dev.xml.j2").resolve())
    assert "provider" in source["var_file_values"]
    assert source["var_file_values"]["phase_lead"] == "lead"
    assert source["var_file_values"]["worktree_path"] == "/tmp/work"
    assert source["var_file_values"]["base_commit"] == "abc123"
