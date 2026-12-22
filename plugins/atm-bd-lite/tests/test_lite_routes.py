"""Exercise inert route scripts with controlled requests and beads."""

import json
import os
import subprocess
import sys
import pytest
from atm_bd.models.beads import Bead
from atm_bd.models.route_contract import load_model, load_script
from atm_bd_types import Hook, HookReply, HookRequest, Refusal

from .hook_support import REPO, ROOT, request

sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(REPO / "tests/python"))
from route_double import BEADS


def invoke(
    script,
    model,
    values,
    bead,
    *,
    hook="task.close",
    caller="dev",
    assignee=None,
    others=None,
):
    raw = json.loads(
        request(
            hook,
            caller=caller,
            assignee=assignee,
            values={"phase": "lite", **values},
            outcome="refused" if model == "Refused" else "completed",
        )
    )
    typ = (
        "qa-findings"
        if model == "Findings"
        else "task-refused"
        if model == "Refused"
        else "dev-close"
    )
    raw["request"]["message_source"]["Template"]["raw_file_bytes"] = list(
        f"---\nmetadata:\n  type: {typ}\n---\nbody".encode()
    )
    req = HookRequest.parse(json.dumps(raw))
    assert req.hook == hook
    variables = load_model("models.close:" + model).model_validate(
        {"phase": "lite", **values}
    )
    rows = {key: Bead.model_validate(value) for key, value in BEADS.items()}
    rows.update(
        {
            "t1": Bead.model_validate(
                {
                    "id": "t1",
                    "labels": ["stage:qa" if model == "Findings" else "stage:dev"],
                    **bead,
                }
            ),
            **(others or {}),
        }
    )
    run = load_script(ROOT / "scripts" / script)
    run.__globals__["read"] = lambda req, ids, deadline: {
        key: rows[key] for key in ids if key in rows
    }
    kind = {
        "task.close": Hook.TASK_CLOSE,
        "task.start": Hook.TASK_START,
        "task.assign": Hook.TASK_ASSIGN,
    }[hook]
    reply = run(req, variables)
    return json.loads(
        (HookReply.refused(reply) if isinstance(reply, Refusal) else reply).to_json(
            kind
        )
    )


@pytest.fixture(autouse=True)
def no_process(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("route scripts must not invoke commands")

    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(os, "system", forbidden)


@pytest.mark.parametrize(
    "status,owner,expected",
    [
        ("closed", "dev", "handled"),
        ("open", "dev", "refused"),
        ("open", "other", "handled"),
        ("open", "dev@other", "handled"),
    ],
)
def test_close_only_requires_owner_to_close(status, owner, expected):
    reply = invoke(
        "close_common.py",
        "ShaEvidence",
        {"head": "a" * 40},
        {"status": status, "assignee": owner},
    )
    assert reply["result"] == expected
    if expected == "refused":
        assert reply["message"].startswith("BEAD_NOT_CLOSED:")
    else:
        assert [a["command"] for a in reply["atm-action"]] == [
            "task.close",
            "cron.trigger",
        ]


@pytest.mark.parametrize(
    "status,owner,expected",
    [
        ("in_progress", "dev", "refused"),
        ("hooked", "dev@team", "refused"),
        ("open", "dev", "handled"),
        ("hooked", "dev@other", "handled"),
    ],
)
def test_refused_close_checks_claim(status, owner, expected):
    reply = invoke(
        "close_common.py",
        "Refused",
        {"reason_md": "blocked"},
        {"status": status, "assignee": owner},
    )
    assert reply["result"] == expected
    if expected == "refused":
        assert reply["message"].startswith("BEAD_STILL_CLAIMED:")


@pytest.mark.parametrize(
    "owner,expected",
    [
        ("dev", True),
        ("dev@team", True),
        ("dev@other", False),
        ("other", False),
        (None, False),
    ],
)
@pytest.mark.parametrize(
    "hook,script,model,assignee",
    [
        ("task.start", "route_owner.py", "PhaseVars", None),
        ("task.assign", "route_owner.py", "PhaseVars", "dev"),
    ],
)
def test_assign_and_start_compare_full_identity(
    owner, expected, hook, script, model, assignee
):
    reply = invoke(script, model, {}, {"assignee": owner}, hook=hook, assignee=assignee)
    assert reply["result"] == ("pass-through" if expected else "refused")
    if not expected:
        assert reply["message"].startswith("TASK_NOT_ASSIGNEE:")


@pytest.mark.parametrize(
    "hook,caller,assignee,expected",
    [
        ("task.start", "lead", "dev", "refused"),
        ("task.start", "dev", "other", "pass-through"),
        ("task.assign", "dev", None, "refused"),
    ],
)
def test_owner_route_uses_hook_specific_identity(hook, caller, assignee, expected):
    reply = invoke(
        "route_owner.py",
        "PhaseVars",
        {},
        {"assignee": "dev"},
        hook=hook,
        caller=caller,
        assignee=assignee,
    )
    assert reply["result"] == expected


def test_findings_use_supplied_sprint_and_findings():
    sprint = Bead.model_validate(
        {"id": "s1", "dependencies": [{"type": "blocks", "depends_on_id": "f1"}]}
    )
    finding = Bead.model_validate({"id": "f1", "metadata": {"severity": "blocking"}})
    vars = {"sprint": "s1", "ids": ["f1"]}
    values = load_model("models.close:Findings").model_validate(
        {"phase": "lite", **vars}
    )
    assert values.phase == "lite"
    assert (
        invoke(
            "close_common.py",
            "Findings",
            vars,
            {"status": "closed", "metadata": {"sprint_bead": "s1"}},
            others={"s1": sprint, "f1": finding},
        )["result"]
        == "handled"
    )
    assert invoke(
        "close_common.py",
        "Findings",
        vars,
        {"status": "closed", "metadata": {"sprint_bead": "s1"}},
        others={"s1": sprint},
    )["message"].startswith("FINDINGS_NOT_POURED:")
    assert (
        invoke(
            "close_common.py",
            "Findings",
            vars,
            {"status": "closed", "metadata": {"sprint_bead": "other"}},
            others={"s1": sprint, "f1": finding},
        )["result"]
        == "refused"
    )


def test_self_certified_close_requires_commit_evidence():
    values = {"certify": "I certify bead t1 is closed"}
    assert (
        invoke(
            "close_common.py",
            "ShaEvidence",
            {**values, "head": "a" * 40},
            {"status": "open", "assignee": "dev"},
        )["result"]
        == "handled"
    )
    for evidence in ({}, {"head": "bad"}):
        reply = invoke(
            "close_common.py", "ShaEvidence", {**values, **evidence}, {"status": "open"}
        )
        assert reply["message"].startswith("FIX_EVIDENCE:")


@pytest.mark.parametrize("sha,valid", [(None, False), ("bad", False), ("a" * 40, True)])
def test_certified_qa_requires_sha_evidence(sha, valid):
    values = {"certify": "I certify bead t1 is closed", "sha": sha}
    reply = invoke("close_common.py", "Findings", values, {"status": "open"})
    assert reply["result"] == ("handled" if valid else "refused")
    if not valid:
        assert reply["message"].startswith("FIX_EVIDENCE:")


def test_blocking_finding_requires_sprint_dependency():
    sprint = Bead.model_validate({"id": "s1", "dependencies": []})
    finding = Bead.model_validate({"id": "f1", "metadata": {"severity": "blocking"}})
    reply = invoke(
        "close_common.py",
        "Findings",
        {"sprint": "s1", "ids": ["f1"]},
        {"status": "closed", "metadata": {"sprint_bead": "s1"}},
        others={"s1": sprint, "f1": finding},
    )
    assert reply["message"].startswith("FINDINGS_NOT_POURED:")


def test_certified_refusal_bypasses_unavailable_bead():
    reply = invoke(
        "close_common.py",
        "Refused",
        {"reason_md": "blocked", "certify": "I certify bead t1 is closed"},
        {"status": "hooked", "assignee": "dev"},
    )
    assert reply["result"] == "handled"


def test_declared_routes_have_importable_models_and_scripts():
    import tomllib

    profile = tomllib.loads((ROOT / "profile.toml").read_text())
    pairs = set()
    for row in profile["routes"]:
        assert load_model(row["model"])
        assert load_script(ROOT / row["script"])
        for typ in row["types"]:
            pair = (row["hook"], typ)
            assert pair not in pairs
            pairs.add(pair)
    assert {
        ("task.close", "dev-close"),
        ("task.close", "qa-findings"),
        ("task.assign", "dev-assignment"),
        ("task.start", "task-start"),
    } <= pairs


@pytest.mark.parametrize(
    "owner,agent,agent_team,expected",
    [
        ("comp", "comp", "team", True),
        ("comp@team", "comp", "team", True),
        ("comp@other", "comp", "other", True),
        ("comp", "comp", "other", False),
        ("comp@team", "comp", "other", False),
        ("comp@other", "comp", "team", False),
        ("comp", "other", "team", False),
        (None, "comp", "team", False),
    ],
)
def test_start_owner_eight_identity_cases(owner, agent, agent_team, expected):
    payload = json.loads(request("task.start", caller=agent))
    payload["caller"]["team"] = agent_team
    payload["request"]["caller_team"] = agent_team
    req = HookRequest.parse(json.dumps(payload))
    model = load_model("atm_bd.models.route_contract:PhaseVars").model_validate(
        {"phase": "lite"}
    )
    run = load_script(ROOT / "scripts/route_owner.py")
    bead = Bead.model_validate({"id": "t1", "assignee": owner, "labels": ["stage:dev"]})
    run.__globals__["read"] = lambda req, ids, deadline: {"t1": bead}
    reply = run(req, model)
    result = json.loads(
        (HookReply.refused(reply) if isinstance(reply, Refusal) else reply).to_json(
            Hook.TASK_START
        )
    )
    assert result["result"] == ("pass-through" if expected else "refused")


@pytest.mark.parametrize("name", ["task-start", "task-assign", "task-close", "cron"])
def test_route_specs_have_declared_values_and_reachable_decisions(name):
    import yaml

    spec = yaml.safe_load((ROOT / "diagrams" / f"{name}.yaml").read_text())
    nodes = {node["id"]: node for node in spec["decisions"]}
    assert spec["start"] in nodes
    assert set(spec["baseline"]) == set(spec["inputs"])
    seen, pending, edge_ids = set(), [spec["start"]], set()
    while pending:
        current = pending.pop()
        if current in seen or current not in nodes:
            continue
        seen.add(current)
        edges = nodes[current]["edges"]
        assert sum(bool(edge.get("baseline")) for edge in edges) == 1
        for edge in edges:
            assert edge["id"] not in edge_ids
            edge_ids.add(edge["id"])
            assert edge["to"] in nodes or edge["to"] in spec["outcomes"]
            for key, value in edge.get("given", {}).items():
                assert value in spec["inputs"][key]["values"]
            pending.append(edge["to"])
    assert seen == set(nodes)


def test_findings_support_stage_specific_metadata_models():
    from atm_bd.models.beads import FindingBead, QaBead

    raw = json.loads(request("task.close", values={"phase": "lite", "ids": ["f1"]}))
    raw["request"]["message_source"]["Template"]["raw_file_bytes"] = list(
        b"---\nmetadata:\n  type: qa-findings\n---\nbody"
    )
    req = HookRequest.parse(json.dumps(raw))
    variables = load_model("models.close:Findings").model_validate(
        {"phase": "lite", "sprint": "s1", "ids": ["f1"]}
    )
    qa = QaBead.model_validate(
        {
            "id": "t1",
            "status": "closed",
            "labels": ["stage:qa"],
            "metadata": {
                "branch": "b",
                "worktree": "/w",
                "pr_target": "main",
                "difficulty": "normal",
                "checked_bead": "x",
                "round": 1,
                "reviewers_round1": ["qa"],
                "sprint_bead": "s1",
            },
        }
    )
    finding = FindingBead.model_validate(
        {
            "id": "f1",
            "metadata": {
                "severity": "blocking",
                "reviewer": "qa",
                "found_at_commit": "abc",
            },
        }
    )
    sprint = Bead.model_validate(
        {"id": "s1", "dependencies": [{"type": "blocks", "depends_on_id": "f1"}]}
    )
    run = load_script(ROOT / "scripts/close_common.py")
    rows = {"t1": qa, "s1": sprint, "f1": finding}
    run.__globals__["read"] = lambda req, ids, deadline: {
        key: rows[key] for key in ids if key in rows
    }
    assert (
        json.loads(run(req, variables).to_json(Hook.TASK_CLOSE))["result"] == "handled"
    )


def test_extra_refusal_field_does_not_bypass_completed_close():
    reply = invoke(
        "close_common.py",
        "ShaEvidence",
        {"head": "a" * 40, "reason_md": "not a refusal"},
        {"status": "open", "assignee": "dev"},
    )
    assert reply["message"].startswith("BEAD_NOT_CLOSED:")


class MissingBd:
    def __init__(self, *_, **__):
        pass

    def show(self, ids):
        from atm_bd.bd import BdError

        # Captured from bd 1.3.4: `bd show <missing> --json` exits 1 with this stderr.
        raise BdError(
            f"bd command failed: bd show {ids[0]} --json: Issue {ids[0]} not found\n"
            f"Hint: this ID may have never existed, or may reference a deleted/purged"
            f" record with no trace left in the live database — try 'bd history {ids[0]}'"
        )


def test_owner_route_task_not_a_bead_is_not_applicable(monkeypatch):
    req = HookRequest.parse(request("task.start", caller="dev"))
    model = load_model("atm_bd.models.route_contract:PhaseVars").model_validate(
        {"phase": "lite"}
    )
    run = load_script(ROOT / "scripts/route_owner.py")
    monkeypatch.setitem(run.__globals__, "Bd", MissingBd)
    reply = run(req, model)
    assert json.loads(reply.to_json(Hook.TASK_START))["result"] == "not-applicable"


def test_close_task_not_a_bead_is_not_applicable(monkeypatch):
    req = HookRequest.parse(request("task.close", caller="dev"))
    model = load_model("models.close:LiteVars").model_validate({"phase": "lite"})
    run = load_script(ROOT / "scripts/close_common.py")
    monkeypatch.setitem(run.__globals__["read"].__globals__, "Bd", MissingBd)
    reply = run(req, model)
    assert json.loads(reply.to_json(Hook.TASK_CLOSE))["result"] == "not-applicable"


@pytest.mark.records("REQ-ABL-0038")
def test_close_multi_bead_read_uses_collector(monkeypatch):
    from types import SimpleNamespace
    from atm_bd.collectors import Result

    run = load_script(ROOT / "scripts/close_common.py")
    read = run.__globals__["read"]
    calls = []

    def collect(phase, root, repo, **kwargs):
        calls.append((phase, kwargs))
        return Result({"rows": [{"id": "sprint"}, {"id": "finding"}]})

    monkeypatch.setitem(read.__globals__, "bd", SimpleNamespace(collect=collect))
    found = read(SimpleNamespace(phase="lite"), ["sprint", "finding"], 123.0)
    assert set(found) == {"sprint", "finding"}
    assert calls == [("lite", {"deadline": 123.0, "ids": ["sprint", "finding"]})]
