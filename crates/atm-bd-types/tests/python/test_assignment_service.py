"""Drive the shared assignment service through explicit ATM snapshots, without time."""

from pathlib import Path

import pytest
from atm_bd.assignment import AssignmentAttempts
from atm_bd.cron_execute import assignment_action, execute
from atm_bd_types import Assign, AssignVars


def assignment(template="task.xml.j2", bead="one"):
    return Assign(bead, "worker", bead, template, AssignVars(bead, "phase", "example"))


def test_template_only_profile_emits_as_phase_lead_and_preserves_variables(tmp_path: Path):
    template = tmp_path / "task.xml.j2"
    template.write_text("task {{ task_id }} {{ instructions }}")
    action = assignment()
    wire = assignment_action(action, tmp_path, tmp_path, "phase-lead", "team", variables={"instructions": ["check"]})
    assert wire["command"] == "task.assign"
    assert wire["as"] == "phase-lead"
    request = wire["request"]
    assert request["caller_identity"] == "phase-lead"
    assert request["caller_team"] == "team"
    assert request["to"] == {"agent": "worker"}
    source = request["message_source"]["Template"]
    assert bytes(source["raw_file_bytes"]) == template.read_bytes()
    assert source["var_file_values"] == {
        "task_id": "one",
        "phase": "phase",
        "profile": "example",
        "instructions": ["check"],
    }


def test_send_missing_confirmation_retry_and_confirmation(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("subprocess.run", lambda *args, **kwargs: pytest.fail("no subprocess expected"))
    (tmp_path / "task.xml.j2").write_text("task {{ task_id }}")
    state = tmp_path / "state"
    action = assignment()
    first = AssignmentAttempts(state)
    selected, held = first.select([action])
    outcomes = execute(selected, tmp_path, tmp_path, state, "lead", "team")
    assert [outcome.kind for outcome in outcomes] == ["ACTION"]
    assert held == set()
    first.acknowledge({"one"})
    unconfirmed = AssignmentAttempts(state)
    assert unconfirmed.select([action]) == ([], {"one"})
    unconfirmed.acknowledge(set())
    retry = AssignmentAttempts(state)
    assert retry.select([action]) == ([action], set())
    retry.acknowledge({"one"})
    confirmed = AssignmentAttempts(state)
    assert confirmed.select([]) == ([], set())
    confirmed.acknowledge(set())
    assert AssignmentAttempts(state).select([]) == ([], set())


def test_failed_template_does_not_record_attempt(tmp_path: Path):
    state = tmp_path / "state"
    attempts = AssignmentAttempts(state)
    selected, _ = attempts.select([assignment("missing.xml.j2")])
    outcome = execute(selected, tmp_path, tmp_path, state, "lead", "team")[0]
    assert outcome.kind == "FAILED"
    attempts.acknowledge(set())
    assert AssignmentAttempts(state).select([assignment()]) == ([assignment()], set())


@pytest.mark.parametrize(
    ("caller", "blockers", "status", "expected"),
    [
        ("other", [], "open", "ASSIGN_NOT_LEAD: Only the lead (lead) assigns. Ask the lead."),
        ("lead", ["blocker"], "open", "BEAD_NOT_READY: one is blocked by blocker. Close the blockers first."),
        ("lead", [], "closed", "BEAD_CLOSED: one is closed. Nothing to assign."),
    ],
)
def test_preparation_refusals_preserve_exact_remedy(tmp_path, caller, blockers, status, expected):
    from types import SimpleNamespace

    from atm_bd import bead
    from atm_bd.assignment import prepare_assignment
    from atm_bd_types import Hook, Stage, Status

    item = bead("one", Status.parse(status), Stage.REVIEW, "worker", open_blockers=blockers, phase="root")
    store = SimpleNamespace(show=lambda _: item, update=lambda *args, **kwargs: pytest.fail("refused write"))
    owner = SimpleNamespace(phase=SimpleNamespace(phase_lead="lead"), repo_root=tmp_path)
    result = prepare_assignment(store, owner, "one", "worker", caller, stages=frozenset({Stage.REVIEW}))
    assert result.message(Hook.TASK_ASSIGN) == expected
