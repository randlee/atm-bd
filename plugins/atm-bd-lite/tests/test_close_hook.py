from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from .hook_support import FakeBd, bead, load, refused, reply_json, request, setup_phase

SHA = "0123456789abcdef0123456789abcdef01234567"


def invoke(
    tmp_path,
    stage,
    rows,
    *,
    values=None,
    outcome="completed",
    status="closed",
    caller="dev",
    configured=True,
):
    if configured:
        setup_phase(tmp_path)
    else:
        (tmp_path / ".atm-bd").mkdir(exist_ok=True)
    rows.setdefault("t1", [bead(stage, status=status, assignee=caller)])
    runner = FakeBd(rows)
    reply = reply_json(
        load("atm-bd-task-hook-impl.py"),
        request("task.close", caller=caller, outcome=outcome, values=values),
        tmp_path,
        runner,
    )
    return reply, runner


@pytest.mark.parametrize(
    "stage,key", [("stage:dev", "head"), ("stage:fix", "sha"), ("stage:land", "head")]
)
def test_commit_stages_require_valid_evidence_and_close(stage, key, tmp_path):
    reply, _ = invoke(tmp_path, stage, {}, values={key: SHA})
    actions = reply["atm-action"]
    assert [action["command"] for action in actions] == ["task.close", "cron.trigger"]


def test_commit_stage_refuses_missing_or_invalid_evidence(tmp_path):
    reply, _ = invoke(tmp_path, "stage:dev", {}, values={"head": "not-a-commit"})
    refused(reply, "FIX_EVIDENCE")


@pytest.mark.parametrize("stage", ["stage:triage", "stage:audit"])
def test_report_stages_close_without_evidence(stage, tmp_path):
    reply, _ = invoke(tmp_path, stage, {})
    assert reply["result"] == "handled"


def test_qa_template_json_vars_are_accepted_by_close_hook(tmp_path):
    template = Path(__file__).resolve().parents[1] / "templates" / "qa.xml.j2"
    assignment = next(
        line.strip()
        for line in template.read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("FINDINGS_VARS=$(jq -cn")
    )
    script = "\n".join(
        [
            f"SHA='{SHA}'",
            'IDS=\'["f1","f2"]\'',
            "WARNING=''",
            "ATM_IDENTITY='qa'",
            "ATM_TEAM='team'",
            assignment,
            'printf "%s" "$FINDINGS_VARS"',
        ]
    )
    rendered = subprocess.run(
        ["bash", "-euc", script], check=True, capture_output=True, text=True
    )
    values = json.loads(rendered.stdout)

    qa = bead("stage:qa", sprint_bead="sprint")
    rows = {
        "t1": [qa],
        "sprint": [{"dependencies": []}],
        "f1": [{"metadata": {"blocking": False}}],
        "f2": [{"metadata": {"blocking": False}}],
    }
    reply, runner = invoke(tmp_path, "stage:qa", rows, values=values)

    assert values["ids"] == ["f1", "f2"]
    assert reply["result"] == "handled"
    assert [call[2] for call in runner.calls] == ["t1", "sprint", "f1", "f2"]


@pytest.mark.parametrize("ids", ["f1", 1, {"id": "f1"}, [""]])
def test_qa_refuses_ids_that_are_not_a_list_of_bead_ids(ids, tmp_path):
    reply, runner = invoke(tmp_path, "stage:qa", {}, values={"ids": ids})

    refused(reply, "FINDINGS_IDS_INVALID")
    assert "JSON array of bead IDs" in reply["message"]
    assert "--argjson ids" in reply["message"]
    assert [call[2] for call in runner.calls] == ["t1"]


def test_qa_pass_can_close_without_findings_ids(tmp_path):
    reply, runner = invoke(
        tmp_path,
        "stage:qa",
        {
            "t1": [bead("stage:qa", sprint_bead="sprint")],
            "sprint": [{"dependencies": []}],
        },
    )

    assert reply["result"] == "handled", reply
    assert [call[2] for call in runner.calls] == ["t1", "sprint"]


def test_qa_accepts_existing_findings_and_a_linked_blocker(tmp_path):
    qa = bead("stage:qa", sprint_bead="sprint")
    rows = {
        "t1": [qa],
        "sprint": [{"dependencies": [{"depends_on_id": "f1", "type": "blocks"}]}],
        "f1": [{"metadata": {"blocking": True}}],
        "f2": [{"metadata": {"blocking": False}}],
    }
    reply, runner = invoke(tmp_path, "stage:qa", rows, values={"ids": ["f1", "f2"]})
    assert reply["result"] == "handled"
    assert [call[2] for call in runner.calls] == ["t1", "sprint", "f1", "f2"]


@pytest.mark.parametrize(
    "rows,ident",
    [
        ({"sprint": [{"dependencies": []}]}, "missing"),
        (
            {
                "sprint": [{"dependencies": []}],
                "f1": [{"metadata": {"blocking": True}}],
            },
            "f1",
        ),
    ],
)
def test_qa_refuses_missing_findings_or_unlinked_blockers(rows, ident, tmp_path):
    rows["t1"] = [bead("stage:qa", sprint_bead="sprint")]
    reply, _ = invoke(tmp_path, "stage:qa", rows, values={"ids": [ident]})
    refused(reply, "FINDINGS_NOT_POURED")


def test_close_refuses_open_bead(tmp_path):
    reply, _ = invoke(tmp_path, "stage:triage", {}, status="in_progress")
    refused(reply, "BEAD_NOT_CLOSED")


@pytest.mark.parametrize("outcome", ["refused", "cancelled"])
def test_unclaimed_refused_or_cancelled_close_is_reissued(outcome, tmp_path):
    reply, _ = invoke(tmp_path, "stage:triage", {}, outcome=outcome, status="closed")
    assert reply["result"] == "handled"


@pytest.mark.parametrize("outcome", ["refused", "cancelled"])
def test_claimed_refused_or_cancelled_close_is_rejected(outcome, tmp_path):
    reply, _ = invoke(
        tmp_path, "stage:triage", {}, outcome=outcome, status="in_progress"
    )
    refused(reply, "BEAD_STILL_CLAIMED")


@pytest.mark.parametrize("labels,phase_file", [([], True), (["stage:dev"], False)])
def test_unrouted_or_unconfigured_close_is_not_applicable(labels, phase_file, tmp_path):
    rows = {"t1": [{**bead("stage:dev"), "labels": labels}]}
    reply, _ = invoke(tmp_path, "stage:dev", rows, configured=phase_file)
    assert reply["result"] == "not-applicable"


def test_bd_failure_and_invalid_request_are_refused(tmp_path):
    setup_phase(tmp_path)
    hook = load("atm-bd-task-hook-impl.py")
    runner = FakeBd({"t1": []}, failures={"t1"})
    refused(
        reply_json(hook, request("task.close"), tmp_path, runner), "CACHE_UNAVAILABLE"
    )
    refused(reply_json(hook, "{", tmp_path, FakeBd({})), "REQUEST_INVALID")
