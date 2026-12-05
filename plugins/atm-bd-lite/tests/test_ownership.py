"""Ownership, composition, and close checks use controlled files and CLI ports."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from atm_bd_types import ErrorId, Hook, HookRequest, Refusal, Stage, Status
from atm_bd_types._native import _bead, _layer, _phase_file, _stack

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "atm-bd-task-hook-impl.py"
SCRIPTS = SCRIPT.parent
HANG_GUARD = 1800
TEST_BD_OPT_OUT = "ATM_SKIP_TEST_BD"
SHA = "0123456789abcdef0123456789abcdef01234567"


def load_script(path: Path = SCRIPT):
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location(
        f"lite_{path.stem.replace('-', '_')}", path
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakePhases:
    def __init__(
        self,
        *,
        roots: dict[str, str] | None = None,
        broken: set[str] | None = None,
        mismatched: set[str] | None = None,
    ):
        self.roots = roots or {}
        self.broken = broken or set()
        self.mismatched = mismatched or set()
        self.calls: list[str] = []

    def load(self, path: str, profile: str):
        assert profile == "lite"
        name = Path(path).stem.removeprefix("phase-")
        self.calls.append(name)
        if name in self.broken:
            return Refusal(ErrorId.PHASE_UNREADABLE, path=path)
        if name in self.mismatched:
            return Refusal(ErrorId.PROFILE_MISMATCH, path=path, profile="lite")
        root = self.roots.get(name)
        return _phase_file(
            "lite", "lead", TEMPLATES, [] if root is None else [("root", root)]
        )


TEMPLATES = [
    (f"/r/t/{name}.j2", "/r/t", b"ok")
    for name in ("refuse", "dev-close", "qa-pass", "qa-findings", "land-close")
]


def phase_files(root: Path, *names: str) -> None:
    config = root / ".atm-bd"
    config.mkdir(exist_ok=True)
    for name in names:
        (config / f"phase-{name}.toml").write_text(
            'profile = "lite"\n', encoding="utf-8"
        )


def rows_for(
    task: dict | None = None, *, root="phase-root", middle="middle"
) -> list[dict]:
    return [
        task or {"id": "task", "issue_type": "task"},
        {"id": root, "parent_id": middle, "edge_from_parent": "parent-child"},
        {"id": middle, "parent_id": "task", "edge_from_parent": "parent-child"},
    ]


def request(
    *,
    outcome: str = "completed",
    report: str = "done",
    phase: str = "bo",
    task_id: str = "task",
) -> HookRequest:
    body = {
        "schema_version": "1.0.0",
        "hook": "task.close",
        "team": "t",
        "phase": phase,
        "caller": {"identity": "qa", "team": "t", "host": None},
        "custom": {},
        "request": {
            "home_dir": "/h",
            "current_dir": "/r",
            "caller_identity": "qa",
            "caller_team": "t",
            "to": {"agent": "lead", "chat_id": "c", "team": "t", "host": None},
            "message_source": {"Inline": report},
            "requires_ack": False,
            "task_id": task_id,
            "task_op": {"op": "close", "outcome": outcome},
            "dry_run": False,
        },
    }
    parsed = HookRequest.parse(json.dumps(body))
    assert isinstance(parsed, HookRequest)
    return parsed


class FakeBeads:
    def __init__(
        self,
        *,
        stage: Stage = Stage.DEV,
        status: Status = Status.IN_PROGRESS,
        assignee: str | None = "qa",
        branch: str | None = "work",
    ):
        self.bead = _bead(
            "task", status, stage, assignee, branch=branch, stack_bead="stack"
        )
        self.stack = _bead(
            "stack",
            Status.OPEN,
            Stage.STACK,
            "lead",
            stack=_stack([_layer("work", SHA, 1, "base")]),
        )
        self.calls: list[str] = []
        self.writes = 0

    def show(self, bead_id: str | None):
        self.calls.append(bead_id or "")
        if bead_id == "task":
            return self.bead
        if bead_id == "stack":
            return self.stack
        return Refusal(ErrorId.BEAD_NOT_FOUND, bead=bead_id or "")

    def update(self, _patch, actor: str):
        assert actor == "qa"
        self.writes += 1


def owner(root: Path, *, name: str = "bo"):
    return importlib.import_module("atm_bd_lite.ownership").OwnedPhase(
        _phase_file("lite", "lead", TEMPLATES, [("root", "phase-root")]),
        name,
        root,
    )


def test_phase_files_are_read_before_bd_and_no_lite_profile_skips_bd(
    tmp_path: Path,
) -> None:
    phase_files(tmp_path, "other")
    phases = FakePhases(mismatched={"other"})
    called = []
    result = importlib.import_module("atm_bd_lite.ownership").owned_phase(
        request(), phases, tmp_path, lambda _task: called.append(True)
    )
    assert result is None
    assert phases.calls == ["other"]
    assert called == []


def test_bd_missing_issue_diagnostic_maps_to_bead_not_found() -> None:
    ownership = importlib.import_module("atm_bd_lite.ownership")
    assert ownership._not_found('resolving issue ID x: no issue found matching "x"')


def test_parent_chain_selects_phase_without_using_labels(tmp_path: Path) -> None:
    phase_files(tmp_path, "bo", "other")
    phases = FakePhases(roots={"bo": "phase-root", "other": "other-root"})
    task = {"id": "task", "issue_type": "bug"}
    rows = [
        task,
        *rows_for(root="phase-root", middle="middle")[1:],
        {
            "id": "other-root",
            "parent_id": "outside",
            "edge_from_parent": "parent-child",
        },
    ]
    calls = []
    result = importlib.import_module("atm_bd_lite.ownership").owned_phase(
        request(), phases, tmp_path, lambda task_id: calls.append(task_id) or rows
    )
    assert result.name == "bo"
    assert calls == ["task"]


def test_broken_non_owner_phase_is_skipped(tmp_path: Path) -> None:
    phase_files(tmp_path, "broken", "bo")
    phases = FakePhases(roots={"bo": "phase-root"}, broken={"broken"})
    result = importlib.import_module("atm_bd_lite.ownership").owned_phase(
        request(), phases, tmp_path, lambda _task: rows_for()
    )
    assert result.name == "bo"


@pytest.mark.parametrize(
    "rows", [[], [{}], [{"id": "task", "issue_type": "task"}, {"id": "phase-root"}]]
)
def test_malformed_bd_rows_return_refusal_not_exception(
    tmp_path: Path, rows: list[dict]
) -> None:
    phase_files(tmp_path, "bo")
    phases = FakePhases(roots={"bo": "phase-root"})
    result = importlib.import_module("atm_bd_lite.ownership").owned_phase(
        request(), phases, tmp_path, lambda _task: rows
    )
    assert isinstance(result, Refusal)
    assert result.id == ErrorId.CACHE_UNAVAILABLE


@pytest.mark.parametrize(
    "script", ["atm-bd-task-assign-hook-impl.py", "atm-bd-task-start-hook-impl.py"]
)
def test_assignment_and_start_ignore_non_lite_stage(
    tmp_path: Path, script: str
) -> None:
    class Request:
        task_id = "task"
        phase = "bo"
        caller = "lead"
        assignee = "dev"

        def is_phase_task(self):
            return True

    reply = load_script(SCRIPTS / script).hook(
        Request(), FakeBeads(stage=Stage.OTHER), owner(tmp_path)
    )
    assert "not-applicable" in reply.to_json(None)


def test_real_bd_dep_tree_shape_is_isolated_and_hang_guarded(tmp_path: Path) -> None:
    binary = os.environ.get("ATM_TEST_BD")
    if not binary:
        if os.environ.get(TEST_BD_OPT_OUT) == "1":
            pytest.skip(f"explicit opt-out: {TEST_BD_OPT_OUT}=1")
        pytest.fail("ATM_TEST_BD must name the pinned embedded bd binary")
    home = tmp_path / "home"
    home.mkdir()
    env = {
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
    }

    def bd(*args: str) -> str:
        return subprocess.run(
            [binary, *args],
            cwd=tmp_path,
            env=env,
            check=True,
            capture_output=True,
            text=True,
            timeout=HANG_GUARD,
            stdin=subprocess.DEVNULL,
        ).stdout

    bd("init", "--prefix", "tst", "--non-interactive", "--quiet")
    bd("create", "root", "--id", "tst-root", "--type", "epic", "--quiet")
    middle = json.loads(
        bd(
            "create",
            "middle",
            "--parent",
            "tst-root",
            "--type",
            "epic",
            "--quiet",
            "--json",
        )
    )["id"]
    task = json.loads(
        bd("create", "task", "--parent", middle, "--type", "task", "--quiet", "--json")
    )["id"]
    child = json.loads(
        bd("create", "child", "--parent", task, "--type", "task", "--quiet", "--json")
    )["id"]
    bd("create", "blocker", "--id", "tst-blocker", "--type", "task", "--quiet")
    bd("dep", "add", task, "tst-blocker", "--type", "blocks", "--quiet")
    rows = json.loads(bd("dep", "tree", task, "--max-depth", "50", "--json"))
    by_id = {row["id"]: row for row in rows}
    assert by_id["tst-root"]["parent_id"] == middle
    assert by_id[middle]["parent_id"] == task
    assert by_id["tst-blocker"]["edge_from_parent"] == "blocks"
    assert child not in by_id
    phase_files(tmp_path, "bo")
    phases = FakePhases(roots={"bo": "tst-root"})
    owner = importlib.import_module("atm_bd_lite.ownership").owned_phase(
        request(task_id=task),
        phases,
        tmp_path,
        lambda task_id: json.loads(
            bd("dep", "tree", task_id, "--max-depth", "50", "--json")
        ),
    )
    assert owner.name == "bo"

    qa = json.loads(
        bd("create", "qa", "--parent", middle, "--type", "task", "--quiet", "--json")
    )["id"]
    bd("dep", "add", qa, task, "--type", "blocks", "--quiet")
    qa_rows = json.loads(bd("dep", "tree", qa, "--max-depth", "50", "--json"))
    qa_owner = importlib.import_module("atm_bd_lite.ownership").owned_phase(
        request(task_id=qa), phases, tmp_path, lambda _: qa_rows
    )
    assert qa_owner.name == "bo"


@pytest.mark.parametrize(
    "script", ["atm-bd-task-assign-hook-impl.py", "atm-bd-task-start-hook-impl.py"]
)
def test_assign_start_without_request_phase_file_are_not_applicable(
    tmp_path: Path, script: str
) -> None:
    phase_files(tmp_path, "bo")
    module = importlib.import_module("atm_bd_lite.ownership")
    reply = module.dispatch(
        request(phase="missing"),
        FakePhases(roots={"bo": "phase-root"}),
        tmp_path,
        lambda *_: rows_for(),
        lambda *_: pytest.fail("must not open cache"),
        load_script(SCRIPTS / script).hook,
    )
    assert "not-applicable" in reply.to_json(None)


def test_record_phase_warns_but_does_not_raise_on_failed_update(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    module = importlib.import_module("atm_bd_lite.ownership")
    calls = []

    class Result:
        returncode = 1
        stderr = "failed"

    monkeypatch.setattr(
        module.subprocess,
        "run",
        lambda args, **kw: calls.append((args, kw)) or Result(),
    )
    module.record_phase(tmp_path, "task", "phase-root")
    assert calls[0][0] == [
        "bd",
        "update",
        "task",
        "--set-metadata",
        "phase_bead=phase-root",
    ]
    assert "warning" in capsys.readouterr().err


@pytest.mark.parametrize("assignee", ["dev", None])
def test_assign_records_phase_after_success(
    tmp_path: Path, monkeypatch, assignee
) -> None:
    module = load_script(SCRIPTS / "atm-bd-task-assign-hook-impl.py")

    class Request:
        task_id = "task"
        phase = "bo"
        caller = "lead"
        assignee = "dev"

        def is_phase_task(self):
            return True

    beads = FakeBeads(status=Status.OPEN, assignee=assignee)
    beads.update = lambda _patch, actor: None
    calls = []
    monkeypatch.setattr(
        sys.modules[module.prepare_assignment.__module__],
        "record_phase",
        lambda *args: calls.append(args),
    )
    reply = module.hook(Request(), beads, owner(tmp_path))
    assert "pass-through" in reply.to_json(None)
    assert calls == [(tmp_path, "task", "phase-root")]


@pytest.mark.parametrize("task_id", ["tst-dev", "tst-qa", "tst-land"])
def test_ownership_follows_parent_child_when_bd_repeats_parent_ids(
    tmp_path: Path, task_id: str
) -> None:
    phase_files(tmp_path, "bo")
    phases = FakePhases(roots={"bo": "tst-root"})
    if task_id == "tst-land":
        rows = [
            {"id": task_id},
            {
                "id": "tst-root",
                "parent_id": task_id,
                "edge_from_parent": "parent-child",
            },
        ]
    else:
        sibling = "tst-dev" if task_id == "tst-qa" else "tst-other"
        rows = [
            {"id": task_id},
            {"id": "tst-s1", "parent_id": task_id, "edge_from_parent": "parent-child"},
            {
                "id": "tst-root",
                "parent_id": "tst-s1",
                "edge_from_parent": "parent-child",
            },
            {"id": sibling, "parent_id": task_id, "edge_from_parent": "blocks"},
            {"id": "tst-s1", "parent_id": sibling, "edge_from_parent": "blocks"},
        ]
    result = importlib.import_module("atm_bd_lite.ownership").owned_phase(
        request(task_id=task_id), phases, tmp_path, lambda _: rows
    )
    assert result.name == "bo"


def test_multiple_phase_roots_are_refused_with_remedy(tmp_path: Path) -> None:
    phase_files(tmp_path, "bo", "other")
    phases = FakePhases(roots={"bo": "root-1", "other": "root-2"})
    rows = [
        {"id": "task"},
        {"id": "root-1", "parent_id": "task", "edge_from_parent": "parent-child"},
        {"id": "root-2", "parent_id": "task", "edge_from_parent": "parent-child"},
    ]
    result = importlib.import_module("atm_bd_lite.ownership").owned_phase(
        request(), phases, tmp_path, lambda _: rows
    )
    assert isinstance(result, Refusal) and result.id == ErrorId.PHASE_CONFIG_INVALID
    assert "remove the extra parent-child links and retry" in result.message(
        Hook.TASK_ASSIGN
    )


def test_prepare_assignment_uses_profile_stage_set(tmp_path: Path, monkeypatch) -> None:
    module = importlib.import_module("atm_bd_lite.ownership")
    beads = FakeBeads(stage=Stage.REVIEW, status=Status.OPEN, assignee="dev")
    calls = []
    monkeypatch.setattr(module, "record_phase", lambda *args: calls.append(args))
    assert (
        module.prepare_assignment(beads, owner(tmp_path), "task", "dev", "lead")
        is False
    )
    assert calls == []

    class Request:
        task_id, assignee, caller = "task", "dev", "lead"

        def is_phase_task(self):
            return True

    hook = load_script(SCRIPTS / "atm-bd-task-assign-hook-impl.py")
    assert "not-applicable" in hook.hook(Request(), beads, owner(tmp_path)).to_json(
        None
    )
    assert beads.writes == 0
    assert (
        module.prepare_assignment(
            beads, owner(tmp_path), "task", "dev", "lead", stages={Stage.REVIEW}
        )
        is True
    )
    assert calls == [(tmp_path, "task", "phase-root")]
