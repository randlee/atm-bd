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

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "atm-bd-task-hook.py"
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


def owner(root: Path, *, name: str = "bo", bead_base: str | None = None):
    return load_script().OwnedPhase(
        _phase_file("lite", "lead", TEMPLATES, [("root", "phase-root")]),
        name,
        root,
        bead_base,
    )


def test_phase_files_are_read_before_bd_and_no_lite_profile_skips_bd(
    tmp_path: Path,
) -> None:
    phase_files(tmp_path, "other")
    phases = FakePhases(mismatched={"other"})
    called = []
    result = load_script(SCRIPTS / "ownership.py").owned_phase(
        request(), phases, tmp_path, lambda _task: called.append(True)
    )
    assert result is None
    assert phases.calls == ["other"]
    assert called == []


def test_bd_missing_issue_diagnostic_maps_to_bead_not_found() -> None:
    ownership = load_script(SCRIPTS / "ownership.py")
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
    result = load_script(SCRIPTS / "ownership.py").owned_phase(
        request(), phases, tmp_path, lambda task_id: calls.append(task_id) or rows
    )
    assert result.name == "bo"
    assert calls == ["task"]


def test_broken_non_owner_phase_is_skipped(tmp_path: Path) -> None:
    phase_files(tmp_path, "broken", "bo")
    phases = FakePhases(roots={"bo": "phase-root"}, broken={"broken"})
    result = load_script(SCRIPTS / "ownership.py").owned_phase(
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
    result = load_script(SCRIPTS / "ownership.py").owned_phase(
        request(), phases, tmp_path, lambda _task: rows
    )
    assert isinstance(result, Refusal)
    assert result.id == ErrorId.CACHE_UNAVAILABLE


def test_dispatch_opens_one_owner_cache_and_uses_that_store(tmp_path: Path) -> None:
    phase_files(tmp_path, "bo")
    phases = FakePhases(roots={"bo": "phase-root"})
    beads = FakeBeads()
    opens = []
    module = load_script()
    reply = load_script(SCRIPTS / "ownership.py").dispatch(
        request(),
        phases,
        tmp_path,
        lambda _task: rows_for(),
        lambda name: opens.append(name) or beads,
        module.hook,
        lambda *_args: 0,
    )
    assert opens == ["bo"]
    assert beads.calls == ["task", "stack"]
    assert beads.writes == 1
    assert "handled" in reply.to_json(Hook.TASK_CLOSE)


def test_non_bead_and_non_lite_stage_are_not_applicable(tmp_path: Path) -> None:
    module = load_script()
    assert "not-applicable" in module.hook(
        request(), FakeBeads(stage=Stage.OTHER), owner(tmp_path), lambda *_args: 0
    ).to_json(None)
    missing = FakeBeads()
    missing.show = lambda _id: Refusal(ErrorId.BEAD_NOT_FOUND, bead="task")
    assert "not-applicable" in module.hook(
        request(), missing, owner(tmp_path), lambda *_args: 0
    ).to_json(None)


@pytest.mark.parametrize(
    "script", ["atm-bd-task-assign-hook.py", "atm-bd-task-start-hook.py"]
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


@pytest.mark.parametrize(
    ("code", "expected"), [(1, "BRANCH_MISSING_BASE"), (2, "CACHE_UNAVAILABLE")]
)
def test_git_ancestry_status_is_typed(tmp_path: Path, code: int, expected: str) -> None:
    module = load_script()
    beads = FakeBeads()
    owned = owner(tmp_path, bead_base="base")
    reply = module.hook(request(), beads, owned, lambda *_args: code)
    assert expected in reply.to_json(Hook.TASK_CLOSE)


def test_bead_without_base_never_calls_git(tmp_path: Path) -> None:
    module = load_script()
    beads = FakeBeads()
    reply = module.hook(
        request(),
        beads,
        owner(tmp_path),
        lambda *_args: pytest.fail("git must not run without metadata.base"),
    )
    assert "handled" in reply.to_json(Hook.TASK_CLOSE)


def test_git_ancestry_fetches_and_checks_origin_refs_from_repo_root(
    tmp_path: Path, monkeypatch
) -> None:
    ownership = load_script(SCRIPTS / "ownership.py")
    calls = []

    class Result:
        returncode = 0
        stderr = ""

    def run(args, **kwargs):
        calls.append((args, kwargs))
        return Result()

    monkeypatch.setattr(ownership.subprocess, "run", run)
    assert ownership.git_ancestor(tmp_path, "feature/work", "main", "bo") == 0
    assert calls == [
        (
            ["git", "fetch", "origin", "main", "feature/work"],
            {
                "check": False,
                "capture_output": True,
                "text": True,
                "cwd": tmp_path,
                "timeout": ownership.TIMEOUT_MS / 1000,
            },
        ),
        (
            [
                "git",
                "merge-base",
                "--is-ancestor",
                "origin/main",
                "origin/feature/work",
            ],
            {
                "check": False,
                "capture_output": True,
                "text": True,
                "cwd": tmp_path,
                "timeout": ownership.TIMEOUT_MS / 1000,
            },
        ),
    ]


def test_missing_work_branch_refuses_without_calling_git(tmp_path: Path) -> None:
    module = load_script()
    beads = FakeBeads(branch=None)
    reply = module.hook(
        request(),
        beads,
        owner(tmp_path),
        lambda *_args: pytest.fail("git must not run"),
    )
    assert "STACK_NOT_RECORDED" in reply.to_json(Hook.TASK_CLOSE)


def test_non_assignee_can_close_without_warning(tmp_path: Path) -> None:
    module = load_script()
    beads = FakeBeads(assignee="dev-agent")
    reply = module.hook(request(), beads, owner(tmp_path), lambda *_args: 0)
    wire = json.loads(reply.to_json(Hook.TASK_CLOSE))
    assert beads.writes == 1
    template = wire["atm-action"][0]["request"]["message_source"]["Template"]
    assert not template["explicit_values"].get("warning")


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
    owner = load_script(SCRIPTS / "ownership.py").owned_phase(
        request(task_id=task),
        phases,
        tmp_path,
        lambda task_id: json.loads(
            bd("dep", "tree", task_id, "--max-depth", "50", "--json")
        ),
    )
    assert owner.name == "bo"


def test_close_routes_by_bead_phase_without_walking(
    tmp_path: Path, monkeypatch
) -> None:
    phase_files(tmp_path, "bo")
    phases = FakePhases(roots={"bo": "phase-root"})
    beads = FakeBeads()
    beads.bead = _bead("task", Status.IN_PROGRESS, Stage.DEV, "qa", phase="phase-root")
    opens = []
    seen = []
    module = load_script(SCRIPTS / "ownership.py")
    monkeypatch.setattr(
        module.subprocess,
        "run",
        lambda *_a, **_kw: type(
            "Result",
            (),
            {
                "stdout": '[{"metadata":{"base":"main","phase_bead":"phase-root"}}]',
                "returncode": 0,
            },
        )(),
    )
    result = module.dispatch(
        request(phase="other"),
        phases,
        tmp_path,
        lambda *_: pytest.fail("must not walk"),
        lambda name: opens.append(name) or beads,
        lambda _req, _beads, owned, _ancestry: (
            seen.append((owned.name, owned.bead_base)) or "selected"
        ),
        lambda *_: 0,
        close=True,
    )
    assert result == "selected"
    assert opens == ["bo"]
    assert seen == [("bo", "main")]


@pytest.mark.parametrize("phase_root", [None, "different-root"])
def test_close_missing_task_phase_file_is_not_applicable(
    tmp_path: Path, monkeypatch, phase_root
) -> None:
    phase_files(tmp_path, "bo")
    module = load_script(SCRIPTS / "ownership.py")
    monkeypatch.setattr(
        module,
        "run_command",
        lambda *_: type(
            "Result",
            (),
            {
                "returncode": 0,
                "stdout": json.dumps([{"metadata": {"phase_bead": phase_root}}]),
            },
        )(),
    )
    reply = module.dispatch(
        request(phase="missing"),
        FakePhases(roots={"bo": "phase-root"}),
        tmp_path,
        lambda *_: pytest.fail("must not walk"),
        lambda *_: pytest.fail("must not open cache"),
        lambda *_: pytest.fail("must not handle"),
        lambda *_: 0,
        close=True,
    )
    assert "not-applicable" in reply.to_json(Hook.TASK_CLOSE)


@pytest.mark.parametrize(
    "script", ["atm-bd-task-assign-hook.py", "atm-bd-task-start-hook.py"]
)
def test_assign_start_without_request_phase_file_are_not_applicable(
    tmp_path: Path, script: str
) -> None:
    phase_files(tmp_path, "bo")
    module = load_script(SCRIPTS / "ownership.py")
    reply = module.dispatch(
        request(phase="missing"),
        FakePhases(roots={"bo": "phase-root"}),
        tmp_path,
        lambda *_: rows_for(),
        lambda *_: pytest.fail("must not open cache"),
        load_script(SCRIPTS / script).hook,
        lambda *_: 0,
    )
    assert "not-applicable" in reply.to_json(None)


def test_record_phase_warns_but_does_not_raise_on_failed_update(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    module = load_script(SCRIPTS / "ownership.py")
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
    module = load_script(SCRIPTS / "atm-bd-task-assign-hook.py")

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
    monkeypatch.setattr(module, "record_phase", lambda *args: calls.append(args))
    reply = module.hook(Request(), beads, owner(tmp_path))
    assert "pass-through" in reply.to_json(None)
    assert calls == [(tmp_path, "task", "phase-root")]


def test_close_with_no_lite_stage_is_not_applicable(
    tmp_path: Path, monkeypatch
) -> None:
    phase_files(tmp_path, "bo")
    beads = FakeBeads(stage=Stage.OTHER)
    module = load_script(SCRIPTS / "ownership.py")
    monkeypatch.setattr(
        module,
        "run_command",
        lambda *_: type(
            "Result",
            (),
            {"returncode": 0, "stdout": '[{"metadata":{"phase_bead":"phase-root"}}]'},
        )(),
    )
    reply = module.dispatch(
        request(),
        FakePhases(roots={"bo": "phase-root"}),
        tmp_path,
        lambda *_: pytest.fail("unexpected walk"),
        lambda _: beads,
        load_script().hook,
        lambda *_: 0,
        close=True,
    )
    assert "not-applicable" in reply.to_json(Hook.TASK_CLOSE)


def test_close_without_phase_is_not_applicable(tmp_path: Path, monkeypatch) -> None:
    phase_files(tmp_path, "bo")
    module = load_script(SCRIPTS / "ownership.py")
    monkeypatch.setattr(
        module,
        "run_command",
        lambda *_: type(
            "Result", (), {"returncode": 0, "stdout": '[{"metadata":{}}]'}
        )(),
    )
    opens = []
    result = module.dispatch(
        request(),
        FakePhases(roots={"bo": "phase-root"}),
        tmp_path,
        lambda *_: pytest.fail("unexpected walk"),
        lambda name: opens.append(name) or FakeBeads(),
        lambda *_: "handled",
        lambda *_: 0,
        close=True,
    )
    assert "not-applicable" in result.to_json(Hook.TASK_CLOSE)
    assert opens == []
