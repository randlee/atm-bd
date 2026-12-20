"""The bindings delegate to the Rust: transitions, requests, verdicts, guarded writes, records and the wheel tag."""

from __future__ import annotations

import importlib.metadata

import pytest
from atm_bd_types import (
    Assign,
    AssignTransition,
    AssignVars,
    BeadPatch,
    CloseTransition,
    ErrorId,
    FixEvidence,
    Hook,
    HookAction,
    HookReply,
    HookRequest,
    Merged,
    Notify,
    Outcome,
    Params,
    PatchKind,
    PhaseConfig,
    PhaseFacts,
    Profile,
    QaFail,
    QaPass,
    Refusal,
    RemoteBranch,
    Report,
    Route,
    Stage,
    StartTransition,
    Status,
    Template,
    load_phase_config,
)
from atm_bd_types._native import _bead, _layer, _phase_file
from conftest import SHA, pass_report, request_json

S = Status
TEMPLATES = [
    (f"/r/t/{n}.md.j2", "/r/t", b"ok") for n in ("refuse", "dev-close", "qa-pass", "qa-findings", "land-close")
]


def parse(hook: str, report: str = "", op: dict[str, str] | None = None, to: str | None = None) -> HookRequest:
    req = HookRequest.parse(request_json(hook, report, op, to))
    assert isinstance(req, HookRequest), req
    return req


@pytest.mark.parametrize(
    ("status", "assignee", "expected"),
    [
        (S.OPEN, "dev", AssignTransition.ASSIGN_SAME),
        (S.IN_PROGRESS, None, AssignTransition.ASSIGN),
        (S.CLOSED, "dev", AssignTransition.ASSIGN_CLOSED),
        (S.DEFERRED, None, AssignTransition.ASSIGN_NOT_READY),
    ],
)
def test_assign_select(status: Status, assignee: str | None, expected: AssignTransition) -> None:
    assert AssignTransition.select(status, assignee, "dev") == expected


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (S.OPEN, StartTransition.START),
        (S.IN_PROGRESS, StartTransition.START_AGAIN),
        (S.CLOSED, StartTransition.START_CLOSED),
        (S.BLOCKED, StartTransition.START_NOT_READY),
    ],
)
def test_start_select(status: Status, expected: StartTransition) -> None:
    assert StartTransition.select(status) == expected


def test_close_select_by_outcome_stage_and_verdict() -> None:
    qa, dev = _bead("q", S.IN_PROGRESS, Stage.QA), _bead("d", S.IN_PROGRESS, Stage.DEV)
    completed = {"op": "close", "outcome": "completed"}
    assert (
        CloseTransition.select(parse("task.close", "", {"op": "close", "outcome": "refused"}), qa)
        == CloseTransition.GIVE_BACK
    )
    assert CloseTransition.select(parse("task.close", "done", completed), dev) == CloseTransition.WORK_CLOSE
    assert CloseTransition.select(parse("task.close", pass_report(), completed), qa) == CloseTransition.QA_PASS
    no_verdict = CloseTransition.select(parse("task.close", "no block", completed), qa)
    assert isinstance(no_verdict, Refusal) and no_verdict.id == ErrorId.QA_VERDICT
    assert "cause=no fenced verdict block" in repr(no_verdict)


def test_request_fields_and_bad_stdin() -> None:
    req = parse("task.assign", "hi", to="dev")
    assert (req.phase, req.phase_config_path, req.caller, req.task_id, req.assignee) == (
        "bo",
        ".atm-bd/phase-bo.toml",
        "qa",
        "bo-3",
        "dev",
    )
    assert (req.team, req.caller_team, req.assignee_team, req.outcome) == ("t", "t", "t", None)
    assert req.is_phase_task() and req.close_report == "hi" and req.close_reason == "hi"
    bad = HookRequest.parse("{")
    assert isinstance(bad, Refusal) and bad.id == ErrorId.REQUEST_INVALID
    assert "cause=" in repr(bad)


@pytest.mark.parametrize(
    ("name", "expected"),
    [("completed", Outcome.COMPLETED), ("refused", Outcome.REFUSED), ("cancelled", Outcome.CANCELLED)],
)
def test_request_outcome(name: str, expected: Outcome) -> None:
    assert parse("task.close", op={"op": "close", "outcome": name}).outcome == expected


def test_verdicts() -> None:
    report = f'```json\n{{"verdict": "FINDINGS", "sha": "{SHA}", "findings": [{{"id": "f1", "blocking": true}}]}}\n```'
    req = parse("task.close", report, {"op": "close", "outcome": "completed"})
    fail = req.qa_findings()
    assert isinstance(fail, QaFail) and fail.sha == SHA
    assert [(f.id, f.blocking) for f in fail.findings] == [("f1", True)]
    closed = BeadPatch.close(_bead("b", S.OPEN, Stage.QA), fail)
    assert closed.evidence == fail
    wrong = req.qa_pass()
    assert isinstance(wrong, Refusal) and wrong.id == ErrorId.QA_VERDICT


def test_fix_evidence_and_refusal_fix() -> None:
    completed = {"op": "close", "outcome": "completed"}
    fixed = parse("task.close", f'```json\n{{"fixed":"{SHA}"}}\n```', completed).fix_evidence()
    assert isinstance(fixed, FixEvidence) and fixed.sha == SHA and fixed.not_reproducible is None
    unreproducible = parse(
        "task.close", '```json\n{"not_reproducible":"could not reproduce"}\n```', completed
    ).fix_evidence()
    assert isinstance(unreproducible, FixEvidence)
    assert unreproducible.sha is None and unreproducible.not_reproducible == "could not reproduce"

    bad_reports = [
        "no block",
        f'```json\n{{"fixed":"{SHA}"}}\n```\n```json\n{{"fixed":"{SHA}"}}\n```',
        f'```json\n{{"fixed":"{SHA}","extra":true}}\n```',
    ]
    for report in bad_reports:
        refusal = parse("task.close", report, completed).fix_evidence()
        assert isinstance(refusal, Refusal) and refusal.id == ErrorId.FIX_EVIDENCE
    message = HookReply.refused(refusal).to_json(Hook.TASK_CLOSE)
    assert "FIX_EVIDENCE" in message and "--stdin" in message and "not_reproducible" in message


def test_phase_config_parser_returns_typed_config_or_standard_refusal(tmp_path) -> None:
    text = """
phase = "lite"
team = "atm-bd"
phase-lead = "quality-owner"

[plugin]
profile = "atm-bd-lite"
enabled = true
tags = ["one", "two"]
when = 2026-12-02T11:30:00Z
"""
    path = tmp_path / "phase.toml"
    path.write_text(text)
    config = load_phase_config(str(path))
    assert isinstance(config, PhaseConfig)
    assert (config.phase, config.team, config.phase_lead) == ("lite", "atm-bd", "quality-owner")
    assert config.plugin.profile == "atm-bd-lite"
    assert config.external_repo is None
    assert config.integration_branch is None
    path.write_text(
        text.replace('phase-lead = "quality-owner"', 'phase-lead = "quality-owner"\nintegration_branch = "develop"')
    )
    with_branch = load_phase_config(str(path))
    assert isinstance(with_branch, PhaseConfig) and with_branch.integration_branch == "develop"
    assert "integration_branch" not in with_branch.plugin.settings
    for value in ('""', '"   "', "1"):
        path.write_text(
            text.replace('phase-lead = "quality-owner"', f'phase-lead = "quality-owner"\nintegration_branch = {value}')
        )
        invalid_branch = load_phase_config(str(path))
        assert isinstance(invalid_branch, Refusal) and invalid_branch.id == ErrorId.PHASE_CONFIG_INVALID
        assert "integration_branch" in invalid_branch.message(Hook.START)
        assert "Fix it, then run atm-bd start again" in invalid_branch.message(Hook.START)
    assert config.plugin.settings == {
        "enabled": True,
        "tags": ["one", "two"],
        "when": "2026-12-02T11:30:00Z",
    }

    path.write_text(text.replace('team = "atm-bd"\n', ""))
    invalid = load_phase_config(str(path))
    assert isinstance(invalid, Refusal)
    assert invalid.id is ErrorId.PHASE_CONFIG_INVALID
    assert "Invalid phase config" in invalid.message(Hook.START)
    assert "team" in invalid.message(Hook.START)


def test_merged_sha_keeps_string_python_surface_and_validates_constructor() -> None:
    merged = Merged(sha=SHA)
    assert merged.sha == SHA
    with pytest.raises(ValueError, match="not a 40-hex commit id"):
        Merged(sha="bad")


def test_bead_patch_guards_the_snapshot() -> None:
    bead = _bead("b", S.OPEN, Stage.DEV, "dev")
    assert 'Assign { guard: Guard { bead_id: BeadId("b"), status: Open, assignee: Some("dev") }, agent: "qa" }' == repr(
        BeadPatch.assign(bead, "qa")
    )
    assert BeadPatch.start(bead) == BeadPatch.start(bead) != BeadPatch.reopen(bead)
    verdict = parse("task.close", pass_report(), {"op": "close", "outcome": "completed"}).qa_pass()
    assert isinstance(verdict, QaPass)
    assert "QaPass" in repr(BeadPatch.close(bead, verdict))
    with pytest.raises(TypeError):
        BeadPatch.close(bead, "not evidence")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("status", "text"),
    [
        (Status.OPEN, "open"),
        (Status.IN_PROGRESS, "in_progress"),
        (Status.BLOCKED, "blocked"),
        (Status.DEFERRED, "deferred"),
        (Status.CLOSED, "closed"),
    ],
)
def test_status_roundtrip(status: Status, text: str) -> None:
    assert status.as_str() == text and Status.parse(text) == status
    assert Status.parse("unknown") is None


@pytest.mark.parametrize(
    ("stage", "text"),
    [
        (Stage.DEV, "dev"),
        (Stage.FIX, "fix"),
        (Stage.QA, "qa"),
        (Stage.REVIEW, "review"),
        (Stage.LAND, "land"),
        (Stage.STACK, "stack"),
        (Stage.OTHER, "other"),
    ],
)
def test_stage_roundtrip(stage: Stage, text: str) -> None:
    assert stage.as_str() == text and Stage.parse(text) == stage
    assert Stage.parse("unknown") == Stage.OTHER


def test_patch_exposes_typed_snapshot_operation_and_evidence() -> None:
    bead = _bead("b", S.IN_PROGRESS, Stage.DEV, "dev")
    assigned = BeadPatch.assign(bead, "qa")
    assert (assigned.kind, assigned.bead_id, assigned.expected_status, assigned.expected_assignee, assigned.agent) == (
        PatchKind.ASSIGN,
        "b",
        S.IN_PROGRESS,
        "dev",
        "qa",
    )
    assert assigned.evidence is None
    assert BeadPatch.start(bead).kind == PatchKind.START
    assert BeadPatch.reopen(bead).kind == PatchKind.REOPEN
    verdict = parse("task.close", pass_report(), {"op": "close", "outcome": "completed"}).qa_pass()
    assert isinstance(verdict, QaPass)
    closed = BeadPatch.close(bead, verdict)
    assert closed.kind == PatchKind.CLOSE and closed.evidence == verdict and closed.agent is None


def test_bead_blocks_accepts_an_unset_id() -> None:
    bead = _bead("b", S.OPEN, Stage.DEV, blocks_ids=["blocked"])
    assert bead.blocks("blocked") is True
    assert bead.blocks(None) is False


def test_bead_unset_scope_is_none_and_ids_are_nonempty() -> None:
    bead = _bead("b", S.OPEN, Stage.DEV)
    assert (bead.branch, bead.stack_bead, bead.sprint, bead.phase, bead.checked_bead) == (None, None, None, None, None)
    assert bead.layer_for(None) is None
    layer = _layer("", SHA, 7, None)
    assert layer.branch is None and layer.base is None
    with pytest.raises(TypeError, match="empty bead id"):
        _bead("", S.OPEN, Stage.DEV)
    with pytest.raises(TypeError, match="empty sprint id"):
        _bead("b", S.OPEN, Stage.DEV, sprint="")
    with pytest.raises(TypeError, match="empty phase id"):
        _bead("b", S.OPEN, Stage.DEV, phase="")


def test_refused_message_uses_the_parsed_hooks_fix_table() -> None:
    parse("task.assign")
    assert HookReply.refused(Refusal(ErrorId.ASSIGN_NOT_LEAD, lead="fenix")).to_json(Hook.TASK_ASSIGN) == (
        '{"result":"refused","message":"ASSIGN_NOT_LEAD: Only the lead (fenix) assigns. Ask the lead."}'
    )


def test_give_back_reason_and_unknown_template() -> None:
    req = parse("task.close", "", {"op": "close", "outcome": "refused", "reason": "blocked"})
    phase = _phase_file("lite", "lead", TEMPLATES, [("root", "atm-phase-bo")])
    assert phase.key("root") == "atm-phase-bo" and phase.key("nope") is None
    reply = HookReply.handled([HookAction.close(req, phase, phase.template(Template.REFUSE), "blocked")]).to_json(None)
    assert '"var_file_values":{"reason":"blocked"}' in reply and '"outcome":"refused"' in reply
    unknown = HookReply.handled([HookAction.close(req, phase, "/elsewhere.j2", "blocked")]).to_json(Hook.TASK_CLOSE)
    assert unknown == (
        '{"result":"refused","message":"REQUEST_INVALID: Not yours to fix: field=template. The lead has it."}'
    )
    unlisted = [*TEMPLATES[:2], ("", TEMPLATES[2][1], b""), *TEMPLATES[3:]]  # the profile lists no qa-pass template
    phase = _phase_file("other", "lead", unlisted, [])
    refused = HookAction.close(req, phase, phase.template(Template.QA_PASS), "blocked")
    message = HookReply.handled([refused]).to_json(Hook.TASK_CLOSE)
    assert '"result":"refused"' in message and "PHASE_UNREADABLE" in message and "task.close" not in message
    assert "profile=other" in message and "add it under [templates], run atm-bd install, then retry" in message


def test_params_delegate() -> None:
    params = Params([("qa_agent", "qa"), ("max", 3)])
    assert (params.text("qa_agent"), params.int("max"), params.int("qa_agent"), params.text("none")) == (
        "qa",
        3,
        None,
        None,
    )
    with pytest.raises(TypeError):
        Params([("bad", 1.5)])  # type: ignore[list-item]


def test_records_construct_positionally_and_by_name() -> None:
    vars_ = AssignVars("q", "bo", "lite", None, "/tmp/work", "0123456789abcdef0123456789abcdef01234567")
    assert Assign("k", "qa", "q", "t.j2", vars_) == Assign(key="k", to="qa", bead_id="q", template="t.j2", vars=vars_)
    assert Report("k", "config", None, "text").bead_id is None and Notify("lead", ["k"]).keys == ["k"]
    facts = PhaseFacts("bo", 0, _phase_file("lite", "lead", TEMPLATES, []))
    assert facts.ready is None and facts.errors == [] and facts.phase_file.profile == "lite"
    with pytest.raises(TypeError, match='missing field "now"'):
        PhaseFacts("bo")  # type: ignore[call-arg]
    with pytest.raises(TypeError, match="unexpected field"):
        AssignVars("q", "bo", "lite", extra=1)  # type: ignore[call-arg]
    with pytest.raises(ValueError, match="40-hex"):
        RemoteBranch("main", "not-a-sha")
    route = Route("task.close", ["dev-close", "_"], "atm_bd.models:DevClose", "scripts/close.py", ["dev"])
    profile = Profile(
        "lite", ["dev", "qa"], {Hook.TASK_CLOSE: "s.py"}, {Template.REFUSE: "r.j2"}, "policy.toml", routes=[route]
    )
    assert profile.cron is None and profile.hooks == {Hook.TASK_CLOSE: "s.py"} and profile.routes == [route]


def test_bead_exposes_cached_worktree_and_base_commit() -> None:
    from atm_bd_types._native import _bead as bead

    bead_ = bead(
        "work-item",
        Status.OPEN,
        Stage.DEV,
        worktree="/tmp/work-item",
        base_commit="0123456789abcdef0123456789abcdef01234567",
    )
    assert bead_.worktree == "/tmp/work-item"
    assert bead_.base_commit == "0123456789abcdef0123456789abcdef01234567"


def test_wheel_is_abi3() -> None:
    wheel = importlib.metadata.distribution("atm-bd").read_text("WHEEL") or ""
    assert "-abi3-" in wheel, wheel


def test_installed_lite_skills_are_complete_and_versioned() -> None:
    from atm_bd import plugins

    skills = plugins.registry()["atm-bd-lite"] / "skills"
    assert (skills / "atm-bd-lite" / "SKILL.md").is_file()
    frontmatter = (skills / "atm-bd-lite" / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
    version = importlib.metadata.distribution("atm-bd").version
    assert f"version: {version}" in frontmatter.splitlines(), frontmatter


def test_close_error_ids_are_available() -> None:
    assert (
        HookReply.refused(Refusal(ErrorId.BEAD_NOT_CLOSED, bead="bo-3")).to_json(Hook.TASK_CLOSE).find("not closed") > 0
    )
    assert HookReply.refused(Refusal(ErrorId.INBOX_NOT_CLEAR)).to_json(Hook.TASK_CLOSE).find("acknowledge") > 0


def test_assign_wrong_assignee_refusal_identifies_fix():
    message = Refusal(ErrorId.TASK_NOT_ASSIGNEE, bead="dog-qa", agent="qa").message(Hook.TASK_ASSIGN)
    assert "TASK_NOT_ASSIGNEE" in message and "dog-qa" in message
    assert "Update the bead assignee" in message and "retry" in message
