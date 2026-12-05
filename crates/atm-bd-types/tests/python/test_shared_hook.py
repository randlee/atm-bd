"""Deterministic coverage for the shared dev/fix close hook."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import atm_bd_types as types
import pytest
from atm_bd.beads import BdCli, Cache, PhaseTreeBead
from atm_bd.hook import handle, run
from atm_bd_types import ErrorId, Hook, HookReply, Refusal, Stage, Status
from atm_bd_types._native import _bead
from conftest import SHA, request_json

ROOT_ID = "phase-root"
CONFIG = SimpleNamespace(
    external_repo=None,
    plugin=SimpleNamespace(settings={"root": ROOT_ID}),
)
FIX = f'```json\n{{"fixed":"{SHA}"}}\n```'
LAYER = f'```json\n{{"layer":1,"base":"main","head":"{SHA}"}}\n```'


def request(outcome: str = "completed", report: str = FIX) -> types.HookRequest:
    parsed = types.HookRequest.parse(request_json("task.close", report, {"op": "close", "outcome": outcome}))
    assert isinstance(parsed, types.HookRequest)
    return parsed


def bead(
    *,
    status: Status = Status.CLOSED,
    stage: Stage = Stage.DEV,
    assignee: str | None = "qa",
    phase: str | None = ROOT_ID,
    branch: str | None = "feature/work",
) -> types.Bead:
    return _bead("bo-3", status, stage, assignee, branch=branch, phase=phase)


class FakeReader:
    def __init__(self, task: Any = None, inbox: Any = (0, 0)) -> None:
        self.task = task if task is not None else bead()
        self.inbox = inbox
        self.calls: list[str] = []

    def show(self, bead_id: str) -> types.Bead | Refusal:
        self.calls.append(f"show:{bead_id}")
        return self.task

    def phase_tree(self, root: str) -> list[PhaseTreeBead] | Refusal:
        return [PhaseTreeBead(self.task.id, self.task.status, self.task.stage)]

    def inbox_counts(self, caller: str) -> tuple[int, int] | Refusal:
        self.calls.append(f"inbox:{caller}")
        return self.inbox


class FakeProfile:
    def __init__(self, refusal: Refusal | None = None) -> None:
        self.refusal = refusal
        self.calls = 0

    def verify_dev_evidence(self, req: types.HookRequest, task: types.Bead) -> Refusal | None:
        self.calls += 1
        return self.refusal


def write_phase(root: Path, *names: str) -> None:
    directory = root / ".atm-bd"
    directory.mkdir(exist_ok=True)
    for name in names:
        (directory / f"phase-{name}.toml").write_text("phase = 'test'\n", encoding="utf-8")


def loader_for(configs: dict[str, Any]):
    def load(path: str) -> Any:
        return configs[Path(path).stem.removeprefix("phase-")]

    return load


def code(reply: HookReply) -> str:
    wire = json.loads(reply.to_json(Hook.TASK_CLOSE))
    if wire["result"] != "refused":
        return wire["result"]
    return wire["message"].split(":", 1)[0]


def assert_close_then_cron(reply: HookReply, phase: str = "bo") -> None:
    wire = json.loads(reply.to_json(Hook.TASK_CLOSE))
    assert wire["result"] == "handled"
    close, trigger = wire["atm-action"]
    assert close["command"] == "task.close"
    assert close["request"]["task_id"] == "bo-3"
    assert trigger == {
        "command": "cron.trigger",
        "request": {"phase": phase, "delay_secs": 0},
    }


def accepted_handle(
    root: Path,
    task: types.Bead,
    *,
    req: types.HookRequest | None = None,
    inbox: Any = (0, 0),
    policy: FakeProfile | None = None,
    config_loader=None,
) -> tuple[HookReply, FakeReader, FakeProfile]:
    write_phase(root, "bo")
    reader = FakeReader(task, inbox)
    profile = policy or FakeProfile()
    reply = handle(
        req or request(),
        profile,
        root,
        reader,
        config_loader or loader_for({"bo": CONFIG}),
    )
    return reply, reader, profile


def test_no_phase_files_returns_not_applicable_without_reading_bead(tmp_path: Path) -> None:
    reader = FakeReader()
    reply = handle(request(), FakeProfile(), tmp_path, reader)
    assert code(reply) == "not-applicable"
    assert reader.calls == []


def test_missing_bead_is_not_applicable_and_read_failure_is_cache_unavailable(tmp_path: Path) -> None:
    write_phase(tmp_path, "bo")
    missing = FakeReader(Refusal(ErrorId.BEAD_NOT_FOUND, bead="bo-3"))
    assert code(handle(request(), FakeProfile(), tmp_path, missing, loader_for({"bo": CONFIG}))) == "not-applicable"
    failed = FakeReader(Refusal(ErrorId.CACHE_UNAVAILABLE, phase="bo", reason="busy"))
    assert code(handle(request(), FakeProfile(), tmp_path, failed, loader_for({"bo": CONFIG}))) == "CACHE_UNAVAILABLE"


@pytest.mark.parametrize("stage", [Stage.OTHER, Stage.QA, Stage.REVIEW, Stage.LAND, Stage.STACK])
def test_unhandled_bead_roles_are_not_applicable(tmp_path: Path, stage: Stage) -> None:
    reply, _, profile = accepted_handle(tmp_path, bead(stage=stage))
    assert code(reply) == "not-applicable"
    assert profile.calls == 0


@pytest.mark.parametrize("outcome", ["refused", "cancelled"])
@pytest.mark.parametrize("status", [Status.IN_PROGRESS, Status.HOOKED])
def test_give_back_refuses_a_claim_held_by_caller(outcome: str, status: Status, tmp_path: Path) -> None:
    reply, _, _ = accepted_handle(tmp_path, bead(status=status), req=request(outcome, "unable to continue"))
    assert code(reply) == ErrorId.BEAD_STILL_CLAIMED.name
    wire = json.loads(reply.to_json(Hook.TASK_CLOSE))
    assert "bd update bo-3 --status open" in wire["message"]


@pytest.mark.parametrize("outcome", ["refused", "cancelled"])
@pytest.mark.parametrize(
    ("status", "assignee"),
    [
        (Status.OPEN, "qa"),
        (Status.BLOCKED, "qa"),
        (Status.DEFERRED, "qa"),
        (Status.PINNED, "qa"),
        (Status.CLOSED, "qa"),
        (Status.IN_PROGRESS, "other"),
        (Status.HOOKED, None),
    ],
)
def test_other_give_backs_pass_through_without_inbox_or_policy(
    outcome: str, status: Status, assignee: str | None, tmp_path: Path
) -> None:
    reply, reader, profile = accepted_handle(
        tmp_path,
        bead(status=status, assignee=assignee),
        req=request(outcome, "unable to continue"),
    )
    assert_close_then_cron(reply)
    assert reader.calls == ["show:bo-3"]
    assert profile.calls == 0


def test_completed_close_requires_typed_fix_evidence_before_policy(tmp_path: Path) -> None:
    reply, reader, profile = accepted_handle(tmp_path, bead(), req=request("completed", "no evidence"))
    assert code(reply) == ErrorId.FIX_EVIDENCE.name
    assert reader.calls == ["show:bo-3"]
    assert profile.calls == 0


def test_fixed_sha_missing_locally_is_fix_evidence(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("atm_bd.hook.git.sha_exists", lambda *_: False)
    reply, _, profile = accepted_handle(tmp_path, bead())
    assert code(reply) == ErrorId.FIX_EVIDENCE.name
    assert profile.calls == 0


def test_not_reproducible_is_valid_and_completed_close_passes_through(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("atm_bd.hook.git.sha_exists", lambda *_: pytest.fail("no sha to check"))
    report = '```json\n{"not_reproducible":"cannot reproduce"}\n```'
    reply, reader, profile = accepted_handle(tmp_path, bead(), req=request("completed", report))
    assert_close_then_cron(reply)
    assert reader.calls == ["show:bo-3", "inbox:qa"]
    assert profile.calls == 1


def test_accepted_close_returns_original_close_then_cron_trigger(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("atm_bd.hook.git.sha_exists", lambda *_: True)
    reply, _, _ = accepted_handle(tmp_path, bead())

    assert_close_then_cron(reply)


def test_plugin_refusal_precedes_bead_state_and_inbox(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("atm_bd.hook.git.sha_exists", lambda *_: True)
    policy = FakeProfile(Refusal(ErrorId.STACK_NOT_RECORDED, branch="feature/work"))
    reply, reader, _ = accepted_handle(tmp_path, bead(status=Status.OPEN), policy=policy, inbox=(1, 0))
    assert code(reply) == ErrorId.STACK_NOT_RECORDED.name
    assert reader.calls == ["show:bo-3"]


def test_open_bead_refuses_before_inbox(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("atm_bd.hook.git.sha_exists", lambda *_: True)
    reply, reader, _ = accepted_handle(tmp_path, bead(status=Status.OPEN), inbox=(1, 0))
    assert code(reply) == ErrorId.BEAD_NOT_CLOSED.name
    assert reader.calls == ["show:bo-3"]


@pytest.mark.parametrize("inbox", [(1, 0), (0, 2)])
def test_uncleared_inbox_refuses_with_inbox_error_and_string_context(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, inbox: tuple[int, int]
) -> None:
    monkeypatch.setattr("atm_bd.hook.git.sha_exists", lambda *_: True)
    reply, reader, _ = accepted_handle(tmp_path, bead(), inbox=inbox)
    assert code(reply) == ErrorId.INBOX_NOT_CLEAR.name
    assert reader.calls[-1] == "inbox:qa"


def test_inbox_read_failure_is_cache_unavailable(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("atm_bd.hook.git.sha_exists", lambda *_: True)
    reader = FakeReader(bead(), Refusal(ErrorId.CACHE_UNAVAILABLE, phase="bo", reason="atm busy"))
    write_phase(tmp_path, "bo")
    reply = handle(request(), FakeProfile(), tmp_path, reader, loader_for({"bo": CONFIG}))
    assert code(reply) == ErrorId.CACHE_UNAVAILABLE.name


def test_phase_bead_selects_phase_and_invalid_matching_config_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("atm_bd.hook.git.sha_exists", lambda *_: True)
    write_phase(tmp_path, "a", "b")
    cfg_a = SimpleNamespace(external_repo=None, plugin=SimpleNamespace(settings={"root": "root-a"}))
    cfg_b = SimpleNamespace(external_repo=None, plugin=SimpleNamespace(settings={"root": "root-b"}))
    task = bead(phase="root-a")
    reader = FakeReader(task)
    req = request()
    loaded = handle(req, FakeProfile(), tmp_path, reader, loader_for({"a": cfg_a, "b": cfg_b}))
    assert_close_then_cron(loaded, phase="a")

    bad = Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="missing team")
    (tmp_path / ".atm-bd" / "phase-a.toml").write_text("[plugin]\nroot = 'root-a'\n", encoding="utf-8")
    reply = handle(
        req,
        FakeProfile(),
        tmp_path,
        reader,
        lambda path: bad if Path(path).stem.endswith("-a") else cfg_b,
    )
    assert code(reply) == ErrorId.PHASE_CONFIG_INVALID.name
    assert "missing team" in json.loads(reply.to_json(Hook.TASK_CLOSE))["message"]


def test_phase_config_invalid_for_request_phase_is_refused(tmp_path: Path) -> None:
    write_phase(tmp_path, "bo")
    error = Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="malformed config")
    reply = handle(request(), FakeProfile(), tmp_path, FakeReader(bead(phase=None)), lambda _: error)
    assert code(reply) == ErrorId.PHASE_CONFIG_INVALID.name


def test_request_parse_exception_is_a_request_invalid_refusal(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    class BrokenInput:
        def read(self) -> str:
            raise OSError("input unavailable")

    monkeypatch.setattr("atm_bd.hook.sys.stdin", BrokenInput())
    output = json.loads(run(FakeProfile(), cwd=tmp_path, reader=FakeReader()))
    assert output["message"].startswith(f"{ErrorId.REQUEST_INVALID.name}:")


def test_bd_cli_uses_one_injected_runner_for_bead_and_inbox_reads(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def runner(args, **kwargs):
        calls.append(args)
        if args[0] == "bd":
            stdout = json.dumps(
                [{"id": "bo-3", "status": "closed", "labels": ["stage:dev"], "metadata": {"phase_bead": ROOT_ID}}]
            )
        else:
            stdout = json.dumps({"count": 0, "rows": []})
        return subprocess.CompletedProcess(args, 0, stdout, "")

    reader = BdCli(tmp_path, "bo", runner=runner)
    task = reader.show("bo-3")
    assert isinstance(task, types.Bead)
    assert task.phase == ROOT_ID
    assert reader.inbox_counts("qa") == (0, 0)
    assert calls == [
        ["bd", "show", "bo-3", "--json"],
        ["atm", "list", "qa", "--unread", "--json"],
        ["atm", "list", "qa", "--pending-ack", "--json"],
    ]


def test_bd_rows_read_branch_and_stack_bead_from_metadata(tmp_path: Path) -> None:
    # `bd show --json` rows place these fields inside metadata.
    row = {
        "id": "bo-3",
        "title": "dev task",
        "status": "open",
        "priority": 2,
        "labels": ["phase-bo", "stage:dev"],
        "assignee": "dev",
        "dependencies": [],
        "metadata": {
            "branch": "feature/work",
            "stack_bead": "bo-stack",
            "phase_bead": ROOT_ID,
        },
    }
    show_reader = BdCli(
        tmp_path,
        "bo",
        runner=lambda args, **_kwargs: subprocess.CompletedProcess(args, 0, json.dumps([row]), ""),
    )
    shown = show_reader.show("bo-3")
    assert isinstance(shown, types.Bead)
    assert shown.branch == "feature/work"
    assert shown.stack_bead == "bo-stack"

    cache = SimpleNamespace(list=lambda _phase: {"rows": [{"bead": row, "blocked": []}]})
    listed = Cache("bo", cache).list()
    assert not isinstance(listed, Refusal)
    assert [(bead.id, bead.branch) for bead in listed] == [("bo-3", "feature/work")]


def test_bd_read_failure_and_inbox_failure_are_cache_unavailable(tmp_path: Path) -> None:
    def failed(args, **kwargs):
        return subprocess.CompletedProcess(args, 1, "", "database busy")

    reader = BdCli(tmp_path, "bo", runner=failed)
    assert reader.show("bo-3").id == ErrorId.CACHE_UNAVAILABLE
    assert reader.inbox_counts("qa").id == ErrorId.CACHE_UNAVAILABLE


@pytest.mark.parametrize("stdout", ["[]", "null", '"bad response"', "7"])
def test_bd_cli_rejects_non_object_inbox_json_with_context(tmp_path: Path, stdout: str) -> None:
    def runner(args, **kwargs):
        return subprocess.CompletedProcess(args, 0, stdout, "")

    refusal = BdCli(tmp_path, "bo", runner=runner).inbox_counts("qa")
    assert isinstance(refusal, Refusal)
    assert refusal.id == ErrorId.CACHE_UNAVAILABLE
    wire = json.loads(HookReply.refused(refusal).to_json(Hook.TASK_CLOSE))
    assert "atm list returned non-object JSON" in wire["message"]


def test_sha_exists_uses_rev_parse_exit_one_for_absent_commit(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls = []

    def runner(args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 1, "", "")

    monkeypatch.setattr("atm_bd.git.subprocess.run", runner)
    from atm_bd.git import sha_exists

    assert sha_exists(tmp_path, SHA, "bo") is False
    assert calls[0][0] == ["git", "rev-parse", "--verify", "--quiet", f"{SHA}^{{commit}}"]


def test_main_repo_defaults_to_registration_cwd_and_honors_external_repo(tmp_path: Path) -> None:
    from atm_bd.phase import main_repo

    assert main_repo(CONFIG, tmp_path) == tmp_path
    external = SimpleNamespace(external_repo="../code", plugin=CONFIG.plugin)
    assert main_repo(external, tmp_path) == (tmp_path / "../code").resolve()


def test_close_hook_propagates_request_caller_to_atm_children(monkeypatch, tmp_path: Path) -> None:
    import os

    monkeypatch.delenv("ATM_IDENTITY", raising=False)
    seen = []
    monkeypatch.setattr(
        "atm_bd.hook.handle", lambda *_: seen.append(os.environ.get("ATM_IDENTITY")) or HookReply.pass_through()
    )
    raw = request_json("task.close", FIX, {"op": "close", "outcome": "completed"})
    caller = json.loads(raw)["caller"]["identity"]
    assert json.loads(run(FakeProfile(), stdin=raw, cwd=tmp_path, reader=FakeReader()))["result"] == "pass-through"
    assert seen == [caller]
    assert "ATM_IDENTITY" not in os.environ


def test_phase_tree_filters_outside_even_when_tree_reaches_it_through_blocks(tmp_path: Path) -> None:
    calls = []
    tree = [{"id": value, "truncated": False} for value in (ROOT_ID, "bo-1", "bo-2", "bo-3", "outside")]
    rows = [
        {"id": ROOT_ID, "status": "open"},
        {"id": "bo-3", "parent": ROOT_ID, "status": "open", "labels": ["stage:qa"]},
        {"id": "bo-1", "parent": ROOT_ID, "status": "closed", "labels": []},
        {"id": "bo-2", "parent": "bo-1", "status": "in_progress", "labels": []},
        {"id": "outside", "parent": "other-root", "status": "open", "labels": []},
    ]

    def runner(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, json.dumps(tree if args[1] == "dep" else rows), "")

    result = BdCli(tmp_path, "bo", runner=runner).phase_tree(ROOT_ID)
    assert not isinstance(result, Refusal)
    assert [(row.id, row.status, row.stage) for row in result] == [
        ("bo-1", Status.CLOSED, Stage.OTHER),
        ("bo-2", Status.IN_PROGRESS, Stage.OTHER),
        ("bo-3", Status.OPEN, Stage.QA),
    ]
    assert calls == [
        ["bd", "dep", "tree", ROOT_ID, "--direction", "up", "--max-depth", "50", "--json"],
        ["bd", "show", "--json", "--", "bo-1", "bo-2", "bo-3", "outside", ROOT_ID],
    ]


def test_phase_tree_fails_closed_on_truncation_or_missing_details(tmp_path: Path) -> None:
    def runner(args, **kwargs):
        return subprocess.CompletedProcess(args, 0, '[{"id":"phase-root","truncated":true}]', "")

    result = BdCli(tmp_path, "bo", runner=runner).phase_tree(ROOT_ID)
    assert isinstance(result, Refusal)
    assert result.id == ErrorId.CACHE_UNAVAILABLE


@pytest.mark.parametrize("stage", [Stage.QA, Stage.LAND])
def test_qa_land_close_refuses_open_descendants_with_exact_remedy(tmp_path: Path, stage: Stage) -> None:
    write_phase(tmp_path, "bo")
    task = _bead("bo-3", Status.OPEN, stage, "qa", phase=ROOT_ID, stack_bead="bo-stack")
    reader = FakeReader(task)
    reader.phase_tree = lambda root: [
        PhaseTreeBead("bo-3", Status.OPEN, stage),
        PhaseTreeBead("bo-stack", Status.OPEN, Stage.STACK),
        PhaseTreeBead("bo-2", Status.IN_PROGRESS, Stage.DEV),
        PhaseTreeBead("bo-1", Status.OPEN, Stage.FIX),
        PhaseTreeBead("bo-done", Status.CLOSED, Stage.DEV),
    ]
    reply = handle(request(), FakeProfile(), tmp_path, reader, loader_for({"bo": CONFIG}))
    wire = json.loads(reply.to_json(Hook.TASK_CLOSE))
    assert wire == {
        "result": "refused",
        "message": "PHASE_BEADS_OPEN: Phase beads are open: bo-1, bo-2. Close them with `bd close bo-1 bo-2` or reassign them to another phase, then retry.",
    }


@pytest.mark.parametrize("stage", [Stage.QA, Stage.LAND])
def test_qa_land_close_excludes_current_root_and_unique_stack(tmp_path: Path, stage: Stage) -> None:
    write_phase(tmp_path, "bo")
    task = _bead("bo-3", Status.OPEN, stage, "qa", phase=ROOT_ID)
    reader = FakeReader(task)
    reader.phase_tree = lambda root: [
        PhaseTreeBead("bo-3", Status.OPEN, stage),
        PhaseTreeBead("bo-stack", Status.OPEN, Stage.STACK),
        PhaseTreeBead("bo-done", Status.CLOSED, Stage.DEV),
    ]
    assert code(handle(request(), FakeProfile(), tmp_path, reader, loader_for({"bo": CONFIG}))) == "not-applicable"


def test_task_outside_current_phase_tree_is_never_decided(tmp_path: Path) -> None:
    write_phase(tmp_path, "bo")
    reader = FakeReader(bead())
    reader.phase_tree = lambda root: [PhaseTreeBead("inside", Status.OPEN, Stage.DEV)]
    profile = FakeProfile()
    assert code(handle(request(), profile, tmp_path, reader, loader_for({"bo": CONFIG}))) == "not-applicable"
    assert profile.calls == 0 and reader.calls == ["show:bo-3"]


def test_lite_cache_scope_skips_invalid_outside_rows_before_deciding() -> None:
    inside = {"id": "inside", "status": "open", "priority": 1, "labels": ["stage:dev"], "dependencies": []}
    outside = {"id": "outside", "status": "invalid", "priority": "invalid"}
    native = SimpleNamespace(
        list=lambda phase: {
            "rows": [
                {"bead": inside, "blocked": ["outside"]},
                {"bead": outside, "blocked": None},
            ]
        }
    )
    result = Cache("lite", native).list_scoped({"inside"})
    assert not isinstance(result, Refusal)
    assert [row.id for row in result] == ["inside"] and result[0].open_blockers == ("outside",)


def test_qa_close_excludes_open_downstream_land(tmp_path: Path) -> None:
    write_phase(tmp_path, "bo")
    task = _bead("bo-qa", Status.OPEN, Stage.QA, "qa", phase=ROOT_ID)
    reader = FakeReader(task)
    reader.phase_tree = lambda root: [
        PhaseTreeBead("bo-qa", Status.OPEN, Stage.QA),
        PhaseTreeBead("bo-stack", Status.OPEN, Stage.STACK),
        PhaseTreeBead("bo-land", Status.OPEN, Stage.LAND, ("bo-qa",)),
    ]
    wire = json.loads(
        handle(request(), FakeProfile(), tmp_path, reader, loader_for({"bo": CONFIG})).to_json(Hook.TASK_CLOSE)
    )
    assert wire == {"result": "not-applicable"}


def test_public_gate_excludes_transitive_dependents_only() -> None:
    from atm_bd import PhaseTreeBead, qa_land_gate

    task = _bead("qa", Status.OPEN, Stage.QA, "qa", phase=ROOT_ID)
    tree = [
        PhaseTreeBead("qa", Status.OPEN, Stage.QA, (), "sprint"),
        PhaseTreeBead("sprint", Status.OPEN, Stage.OTHER),
        PhaseTreeBead("land", Status.OPEN, Stage.LAND, ("qa",)),
        PhaseTreeBead("after", Status.OPEN, Stage.DEV, ("land",)),
        PhaseTreeBead("unrelated", Status.OPEN, Stage.DEV),
    ]
    refusal = qa_land_gate(task, tree, ROOT_ID)
    assert isinstance(refusal, Refusal)
    assert refusal.message(Hook.TASK_CLOSE) == (
        "PHASE_BEADS_OPEN: Phase beads are open: unrelated. Close them with `bd close unrelated` "
        "or reassign them to another phase, then retry."
    )


def test_land_journal_close_uses_assignee_as_actor() -> None:
    from atm_bd.beads import Cache, CachedBead

    writes = []
    native = SimpleNamespace(write=lambda *args: writes.append(args))
    land = CachedBead("land", "land", Status.OPEN, 1, Stage.LAND, "lead", None, None, None, (), None)
    assert Cache("lite", native).close(land) is None
    assert writes[0][-1] == "lead"
