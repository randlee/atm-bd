from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from atm_bd.models.beads import Bead
from atm_bd.models.route_contract import load_model, load_script
from atm_bd_types import Hook, HookReply, HookRequest, Refusal
from atm_bd_types import Refusal as RequestRefusal

from .hook_support import request

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]


def close(
    stage,
    *,
    status="closed",
    outcome="completed",
    owner="dev",
    values=None,
    others=None,
):
    raw_request = json.loads(
        request("task.close", caller="dev", outcome=outcome, values=values or {})
    )
    kind = "triage-close" if stage == "stage:triage" else "dev-close"
    raw_template = (
        f"---\nmetadata:\n  type: {kind}\ndefaults:\n  phase: lite\n---\nbody".encode()
    )
    raw_request["request"]["message_source"]["Template"]["raw_file_bytes"] = list(
        raw_template
    )
    req = HookRequest.parse(json.dumps(raw_request))
    assert not isinstance(req, RequestRefusal)
    model = {
        "stage:dev": "ShaEvidence",
        "stage:fix": "ShaEvidence",
        "stage:land": "ShaEvidence",
        "stage:qa": "Findings",
        "stage:triage": "LiteVars",
        "stage:audit": "LiteVars",
        "stage:review": "LiteVars",
    }[stage]
    raw = {"phase": "lite", **(values or {})}
    if outcome in ("refused", "cancelled"):
        model, raw = "Refused", {"phase": "lite", "reason_md": "blocked"}
    vars = load_model("models.close:" + model).model_validate(raw)
    rows = {}
    rows["t1"] = Bead.model_validate(
        {
            "id": "t1",
            "status": status,
            "labels": [stage],
            "assignee": owner,
            "metadata": {"sprint_bead": "s1"},
        }
    )
    rows.update(others or {})
    run = load_script(ROOT / "scripts/close_common.py")
    run.__globals__["read"] = lambda req, ids, deadline: {
        key: rows[key] for key in ids if key in rows
    }
    reply = run(req, vars)
    if isinstance(reply, Refusal):
        reply = HookReply.refused(reply)
    return __import__("json").loads(reply.to_json(Hook.TASK_CLOSE))


@pytest.mark.parametrize(
    "stage,key", [("stage:dev", "head"), ("stage:fix", "sha"), ("stage:land", "head")]
)
def test_commit_stages_require_valid_evidence(stage, key):
    reply = close(stage, values={key: "a" * 40})
    assert [action["command"] for action in reply["atm-action"]] == [
        "task.close",
        "cron.trigger",
    ]


@pytest.mark.parametrize("outcome", ["refused", "cancelled"])
def test_refused_close_requires_unclaimed_bead(outcome):
    assert (
        close("stage:triage", outcome=outcome, status="closed")["result"] == "handled"
    )
    assert close("stage:triage", outcome=outcome, status="in_progress")[
        "message"
    ].startswith("BEAD_STILL_CLAIMED:")


def test_closed_task_close_reaches_shared_routed_handler():
    assert close("stage:triage")["result"] == "handled"
    assert close("stage:triage", status="open")["message"].startswith(
        "BEAD_NOT_CLOSED:"
    )
