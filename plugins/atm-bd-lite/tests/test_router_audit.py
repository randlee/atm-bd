"""Regression cases from the locked lite hook audit, through the real worker."""

import json
from pathlib import Path

import pytest
from atm_bd import plugins, route_hook
from atm_bd.bd import Bd

from .hook_support import request

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def harness(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd/phase-lite.toml").write_text(
        '[plugin]\nprofile="atm-bd-lite"\n'
    )
    monkeypatch.setattr(plugins, "registry", lambda: {"atm-bd-lite": ROOT})
    rows = {
        "t1": {
            "id": "t1",
            "status": "closed",
            "assignee": "dev",
            "labels": ["stage:dev"],
            "metadata": {"phase": "lite", "sprint_bead": "s1"},
        },
        "s1": {"id": "s1", "status": "open", "dependencies": []},
    }
    calls = []

    def show(self, ids):
        calls.append(ids)
        return [rows[ident] for ident in ids if ident in rows]

    monkeypatch.setattr(Bd, "show", show)

    def run(
        hook="task.close",
        kind="dev-close",
        values=None,
        outcome="completed",
        caller="dev",
        to=None,
        inline=False,
    ):
        data = json.loads(
            request(
                hook,
                caller=caller,
                assignee=to,
                outcome=outcome,
                values={"phase": "lite", **(values or {})},
            )
        )
        if inline:
            data["request"]["message_source"] = {"Inline": "hello"}
        else:
            template = ROOT / "templates" / f"{kind}.md.j2"
            raw = (
                template.read_bytes()
                if template.exists()
                else f"---\nmetadata:\n  type: {kind}\n---\nbody".encode()
            )
            data["request"]["message_source"]["Template"]["raw_file_bytes"] = list(raw)
        return json.loads(route_hook.worker(json.dumps(data)))

    return rows, calls, run


def test_owner_remedies_survive_worker(harness):
    rows, _, run = harness
    rows["t1"]["assignee"] = "someone"
    start = run("task.start", "task-start")
    assign = run("task.assign", "dev-assignment", to="dev")
    assert "Start only your own task." in start["message"]
    assert "Update the bead assignee" in assign["message"]


def test_wrong_template_uses_declared_model(harness):
    _, _, run = harness
    assert run(kind="qa-pass")["result"] == "handled"


@pytest.mark.parametrize("stage", ["triage", "audit"])
def test_shipped_close_template_is_routed(harness, stage):
    rows, _, run = harness
    rows["t1"]["labels"] = [f"stage:{stage}"]
    assert run(kind=f"{stage}-close")["result"] == "handled"


@pytest.mark.parametrize(
    "hook,kind,inline",
    [
        ("task.start", "task-start", True),
        ("task.assign", "dev-assignment", True),
        ("task.start", "dev-assignment", False),
    ],
)
def test_untyped_or_unmatched_request_is_not_applicable(harness, hook, kind, inline):
    _, calls, run = harness
    assert run(hook, kind, inline=inline)["result"] == "not-applicable"
    assert not calls


def test_refused_outcome_with_dev_template_needs_no_evidence(harness):
    _, _, run = harness
    assert run(kind="dev-close", outcome="refused")["result"] == "handled"


def test_empty_refusal_reason_is_accepted(harness):
    _, _, run = harness
    assert (
        run(kind="task-refused", values={"reason_md": ""}, outcome="refused")["result"]
        == "handled"
    )


def test_invalid_evidence_uses_locked_error_and_blank_head_falls_back(harness):
    _, _, run = harness
    bad = run(values={"head": "bad"})
    assert "FIX_EVIDENCE" in bad["message"] and "40-hex" in bad["message"]
    assert run(values={"head": "", "sha": "a" * 40})["result"] == "handled"


def test_qa_ids_and_sprint_from_bead(harness):
    rows, _, run = harness
    rows["t1"]["labels"] = ["stage:qa"]
    assert (
        "FINDINGS_IDS_INVALID" in run(kind="qa-pass", values={"ids": "bad"})["message"]
    )
    assert (
        run(kind="qa-pass", values={"ids": [], "sprint": "wrong"})["result"]
        == "handled"
    )


def test_handler_exception_is_a_retry_refusal(monkeypatch, capsys):
    import io
    import sys

    def fail(*args):
        raise RuntimeError("controlled failure")

    monkeypatch.setattr(route_hook, "worker", fail)
    monkeypatch.setattr(sys, "argv", ["route_hook.py", "--worker"])
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"hook":"task.close"}'))
    route_hook.main()
    assert json.loads(capsys.readouterr().out) == {
        "result": "refused",
        "message": "hook failed: controlled failure; retry",
    }


def test_self_certification_validates_and_skips_bd(harness):
    _, calls, run = harness
    expected = "I certify bead t1 is closed"
    good = run(values={"head": "a" * 40, "certify": expected})
    assert "FIX_EVIDENCE" in run(values={"certify": expected})["message"]
    assert good["result"] == "handled" and not calls
    bad = run(values={"head": "a" * 40, "certify": "wrong"})
    assert (
        "REQUEST_INVALID" in bad["message"] and expected in bad["message"] and not calls
    )
