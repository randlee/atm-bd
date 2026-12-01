"""Deterministic ownership checks over controlled bd JSON and a real fixture."""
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

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "plugins/atm-bd-lite/scripts/atm-bd-task-hook.py"
TEMPLATES = [(f"/r/t/{name}.j2", "/r/t", b"ok") for name in ("refuse", "dev-close", "qa-pass", "qa-findings", "land-close")]
TASK_ROW = {"id": "task", "issue_type": "task", "labels": ["phase-bo", "stage:dev"]}
MIDDLE_ROW = {"id": "middle", "parent_id": "task", "edge_from_parent": "parent-child"}
ROOT_ROW = {"id": "phase-root", "parent_id": "middle", "edge_from_parent": "parent-child"}


def load_hook():
    scripts = str(SCRIPT.parent)
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    spec = importlib.util.spec_from_file_location("lite_close_hook", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def request(phase: str = "bo", *, report: str = "", outcome: str | None = None) -> HookRequest:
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
            "to": None,
            "message_source": {"Inline": report},
            "requires_ack": False,
            "task_id": "task",
            "task_op": None if outcome is None else {"op": "close", "outcome": outcome},
            "dry_run": False,
        },
    }
    parsed = HookRequest.parse(json.dumps(body))
    assert isinstance(parsed, HookRequest), parsed
    return parsed


class FakePhases:
    def __init__(self, *, root: str | None = "phase-root", refusal: Refusal | None = None,
                 roots: dict[str, str | None] | None = None, mismatched: set[str] | None = None,
                 refusals: dict[str, Refusal] | None = None):
        self.root = root
        self.refusal = refusal
        self.roots = roots or {}
        self.mismatched = mismatched or set()
        self.refusals = refusals or {}
        self.calls: list[str] = []

    def load(self, path: str, profile: str):
        assert profile == "lite"
        self.calls.append(path)
        if self.refusal is not None:
            return self.refusal
        name = Path(path).stem.removeprefix("phase-")
        if name in self.refusals:
            return self.refusals[name]
        if name in self.mismatched:
            return Refusal(ErrorId.PROFILE_MISMATCH, path=path, profile="lite")
        root = self.roots.get(name, self.root)
        keys = [] if root is None else [("root", root)]
        return _phase_file("lite", "lead", TEMPLATES, keys)


class FakeBeads:
    def __init__(self, stage: Stage = Stage.DEV, assignee: str | None = "qa", status: Status = Status.OPEN):
        self.calls: list[str] = []
        self.stage = stage
        self.assignee = assignee
        self.status = status

    def show(self, bead_id: str):
        self.calls.append(bead_id)
        if bead_id == "stack":
            return _bead("stack", Status.OPEN, Stage.STACK, "lead", stack=_stack([
                _layer("work", "0123456789abcdef0123456789abcdef01234567", 1, "base")
            ]))
        return _bead("task", self.status, self.stage, self.assignee, branch="work", stack_bead="stack")

    def update(self, _patch, actor: str):
        assert actor == "qa"


def setup_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / ".beads").mkdir()
    (tmp_path / ".atm-bd").mkdir(exist_ok=True)
    (tmp_path / ".atm-bd/phase-bo.toml").write_text('profile = "lite"\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)


def completed(rows: list[dict]):
    return subprocess.CompletedProcess(["bd", "dep", "tree"], 0, json.dumps(rows), "")


def fake_bd(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, result):
    module = load_hook()
    import ownership
    calls: list[dict] = []

    def run(args, **kwargs):
        calls.append({"args": args, **kwargs})
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(ownership.subprocess, "run", run)
    monkeypatch.setattr(module.CacheStore, "for_phase", staticmethod(lambda _phase: FakeBeads()))
    return module, calls


def test_owned_path_is_order_independent_and_uses_store_cwd_and_hook_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup_repo(tmp_path, monkeypatch)
    module, calls = fake_bd(monkeypatch, tmp_path, completed([TASK_ROW, ROOT_ROW, MIDDLE_ROW]))
    beads = FakeBeads()

    reply = module.hook(request(), beads, FakePhases())

    assert "refused" in reply.to_json(None)
    assert "BEAD_NOT_READY" in reply.to_json(None)
    assert beads.calls == ["task"]
    assert len(calls) == 1
    assert calls[0]["args"] == ["bd", "dep", "tree", "task", "--max-depth", "50", "--json"]
    assert calls[0]["cwd"] == tmp_path
    assert calls[0]["timeout"] == module.TIMEOUT_MS / 1000


def test_descendant_row_does_not_change_parent_ownership(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    setup_repo(tmp_path, monkeypatch)
    rows = [TASK_ROW, ROOT_ROW, MIDDLE_ROW, {
        "id": "child", "parent_id": "task", "edge_from_parent": "parent-child"
    }]
    module, _calls = fake_bd(monkeypatch, tmp_path, completed(rows))

    reply = module.hook(request(), FakeBeads(), FakePhases())

    assert "BEAD_NOT_READY" in reply.to_json(None)


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        ([TASK_ROW, MIDDLE_ROW], "not-applicable"),
        ([TASK_ROW, {"id": "phase-root", "parent_id": "task", "edge_from_parent": "blocks"}], "not-applicable"),
        (
            [
                TASK_ROW,
                {"id": "blocker", "parent_id": "task", "edge_from_parent": "blocks"},
                {"id": "phase-root", "parent_id": "blocker", "edge_from_parent": "parent-child"},
            ],
            "not-applicable",
        ),
        ([{"id": "epic", "issue_type": "epic"}], "not-applicable"),
    ],
)
def test_unowned_or_non_task_rows_return_not_applicable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rows: list[dict], expected: str
) -> None:
    setup_repo(tmp_path, monkeypatch)
    module, _calls = fake_bd(monkeypatch, tmp_path, completed(rows))
    beads = FakeBeads()

    reply = module.hook(request(), beads, FakePhases())

    assert expected in reply.to_json(None)
    assert beads.calls == ["task"]


def test_parallel_phase_ownership_uses_bead_phase_not_request_phase(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup_repo(tmp_path, monkeypatch)
    (tmp_path / ".atm-bd/phase-other.toml").write_text('profile = "other"\n', encoding="utf-8")
    rows = [{**TASK_ROW, "labels": ["phase-other", "stage:dev"]},
            {"id": "other-middle", "parent_id": "task", "edge_from_parent": "parent-child"},
            {"id": "other-root", "parent_id": "other-middle", "edge_from_parent": "parent-child"}]
    phases = FakePhases(roots={"bo": "lite-root", "other": "other-root"}, mismatched={"other"})
    module, calls = fake_bd(monkeypatch, tmp_path, completed(rows))

    selected: list[str] = []

    def store_for_phase(phase: str):
        selected.append(phase)
        return FakeBeads()

    monkeypatch.setattr(module.CacheStore, "for_phase", staticmethod(store_for_phase))
    reply = module.hook(request(phase="bo"), FakeBeads(), phases)

    assert "not-applicable" in reply.to_json(None)
    assert len(calls) == 1
    assert selected == []


def test_cache_scope_uses_phase_matching_the_bead_not_request_phase(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup_repo(tmp_path, monkeypatch)
    (tmp_path / ".atm-bd/phase-actual.toml").write_text('profile = "lite"\n', encoding="utf-8")
    phases = FakePhases(roots={"bo": "not-this-root", "actual": "phase-root"})
    rows = [{**TASK_ROW, "labels": ["phase-actual", "stage:dev"]}, ROOT_ROW, MIDDLE_ROW]
    module, _calls = fake_bd(monkeypatch, tmp_path, completed(rows))
    selected: list[str] = []

    def store_for_phase(phase: str):
        selected.append(phase)
        return FakeBeads()

    monkeypatch.setattr(module.CacheStore, "for_phase", staticmethod(store_for_phase))
    reply = module.hook(request(phase="bo"), FakeBeads(), phases)

    assert selected == ["actual"]
    assert "BEAD_NOT_READY" in reply.to_json(None)


@pytest.mark.parametrize("stage", [Stage.STACK, Stage.OTHER])
def test_non_lite_stage_is_not_applicable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stage: Stage
) -> None:
    setup_repo(tmp_path, monkeypatch)
    module, calls = fake_bd(monkeypatch, tmp_path, FileNotFoundError("bd unavailable"))
    phases = FakePhases()

    reply = module.hook(request(), FakeBeads(stage=stage), phases)

    assert "not-applicable" in reply.to_json(None)
    assert calls == []
    assert phases.calls == []


def test_unrelated_broken_phase_file_does_not_block_owned_close(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup_repo(tmp_path, monkeypatch)
    (tmp_path / ".atm-bd/phase-broken.toml").write_text('profile = "lite"\n', encoding="utf-8")
    phases = FakePhases(roots={"broken": None})
    module, _calls = fake_bd(monkeypatch, tmp_path, completed([TASK_ROW, ROOT_ROW, MIDDLE_ROW]))

    reply = module.hook(
        request(report="completed", outcome="completed"),
        FakeBeads(assignee="qa", status=Status.IN_PROGRESS),
        phases,
    )

    assert '"result":"handled"' in reply.to_json(None)
    assert [Path(path).name for path in phases.calls] == ["phase-bo.toml"]


def test_non_assignee_close_is_handled_with_warning(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    setup_repo(tmp_path, monkeypatch)
    module, _calls = fake_bd(monkeypatch, tmp_path, completed([TASK_ROW, ROOT_ROW, MIDDLE_ROW]))

    reply = module.hook(
        request(report="completed", outcome="completed"),
        FakeBeads(assignee="dev-agent", status=Status.IN_PROGRESS),
        FakePhases(),
    )
    wire = json.loads(reply.to_json(None))
    raw = bytes(wire["atm-action"][0]["request"]["message_source"]["Template"]["raw_file_bytes"])

    assert wire["result"] == "handled"
    assert b"Warning: closing agent qa is not the assignee dev-agent" in raw


def test_dev_close_refuses_when_work_branch_lacks_base(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    setup_repo(tmp_path, monkeypatch)
    module = load_hook()

    def run(args, **kwargs):
        if args[0] == "bd":
            return completed([TASK_ROW, ROOT_ROW, MIDDLE_ROW])
        return subprocess.CompletedProcess(args, 1, "", "not an ancestor")

    monkeypatch.setattr(module.subprocess, "run", run)
    monkeypatch.setattr(module.CacheStore, "for_phase", staticmethod(lambda _phase: FakeBeads()))
    phases = FakePhases()

    reply = module.hook(
        request(report="completed", outcome="completed"),
        FakeBeads(assignee="qa", status=Status.IN_PROGRESS),
        phases,
    )

    message = reply.to_json(Hook.TASK_CLOSE)
    assert "BRANCH_MISSING_BASE" in message
    assert "Rebase work onto base" in message


@pytest.mark.parametrize(
    "failure",
    [
        FileNotFoundError("bd missing"),
        subprocess.TimeoutExpired(["bd", "dep", "tree"], timeout=2.5),
        subprocess.CalledProcessError(1, ["bd", "dep", "tree"]),
    ],
)
def test_bd_process_failures_are_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: Exception) -> None:
    setup_repo(tmp_path, monkeypatch)
    module, calls = fake_bd(monkeypatch, tmp_path, failure)
    reply = module.hook(request(), FakeBeads(), FakePhases())

    assert "refused" in reply.to_json(None)
    assert "CACHE_UNAVAILABLE" in reply.to_json(None)
    assert len(calls) == 1 and calls[0]["timeout"] == 2.5


@pytest.mark.parametrize("stdout", ["{", "[]", '[{"id":"task"}]'])
def test_bad_json_empty_rows_and_missing_keys_are_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stdout: str
) -> None:
    setup_repo(tmp_path, monkeypatch)
    module, _calls = fake_bd(
        monkeypatch, tmp_path, subprocess.CompletedProcess(["bd"], 0, stdout, "")
    )

    reply = module.hook(request(), FakeBeads(), FakePhases())

    assert "refused" in reply.to_json(None)
    assert "CACHE_UNAVAILABLE" in reply.to_json(None)


def test_missing_phase_root_is_refused_with_path_and_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    setup_repo(tmp_path, monkeypatch)
    module, _calls = fake_bd(monkeypatch, tmp_path, completed([TASK_ROW, MIDDLE_ROW, ROOT_ROW]))

    reply = module.hook(request(), FakeBeads(), FakePhases(root=None))
    message = reply.to_json(None)

    assert "PHASE_UNREADABLE" in message
    assert ".atm-bd/phase-bo.toml" in message
    assert "root" in message


@pytest.mark.parametrize("profile_line", ["", 'profile = "other"\n'])
def test_missing_or_undeclared_profile_is_not_applicable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, profile_line: str
) -> None:
    setup_repo(tmp_path, monkeypatch)
    phase_path = tmp_path / ".atm-bd/phase-bo.toml"
    phase_path.write_text(profile_line, encoding="utf-8")
    module, calls = fake_bd(monkeypatch, tmp_path, completed([TASK_ROW]))
    phases = FakePhases(refusal=Refusal(ErrorId.PROFILE_MISMATCH, path=str(phase_path), profile="lite"))

    reply = module.hook(request(), FakeBeads(), phases)

    assert "not-applicable" in reply.to_json(None)
    assert len(calls) == 1



def test_profile_mismatch_is_not_applicable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    setup_repo(tmp_path, monkeypatch)
    phase_path = tmp_path / ".atm-bd/phase-bo.toml"
    phase_path.write_text('profile = "lite"\n', encoding="utf-8")
    module, calls = fake_bd(monkeypatch, tmp_path, completed([TASK_ROW]))
    phases = FakePhases(refusal=Refusal(ErrorId.PROFILE_MISMATCH, path=str(phase_path), profile="lite"))

    reply = module.hook(request(), FakeBeads(), phases)

    assert "not-applicable" in reply.to_json(None)
    assert len(calls) == 1


def test_phase_file_read_failure_for_bead_phase_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    setup_repo(tmp_path, monkeypatch)
    module, calls = fake_bd(monkeypatch, tmp_path, completed([TASK_ROW]))
    phases = FakePhases(refusal=Refusal(ErrorId.PHASE_UNREADABLE, path="phase-bo.toml"))

    reply = module.hook(request(), FakeBeads(), phases)

    assert "PHASE_UNREADABLE" in reply.to_json(None)
    assert len(calls) == 1


def test_assign_hook_ignores_unowned_no_stage_task_before_cache_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup_repo(tmp_path, monkeypatch)
    spec = importlib.util.spec_from_file_location(
        "lite_assign_hook", SCRIPT.with_name("atm-bd-task-assign-hook.py")
    )
    assert spec is not None and spec.loader is not None
    if str(SCRIPT.parent) not in sys.path:
        sys.path.insert(0, str(SCRIPT.parent))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    import ownership

    calls: list[dict] = []
    monkeypatch.setattr(ownership.subprocess, "run", lambda args, **kwargs: (
        calls.append({"args": args, **kwargs}) or completed([{"id": "task", "issue_type": "task", "labels": []}])
    ))

    class Request:
        phase = "bo"
        task_id = "task"

        def is_phase_task(self):
            return True

    class Store:
        def show(self, _task):
            raise AssertionError("unowned task must not be read from phase cache")

    class Phases:
        def load(self, *_args):
            raise AssertionError("unowned task has no phase file")

    reply = module.hook(Request(), Store(), Phases())
    assert "not-applicable" in reply.to_json(None)
    assert len(calls) == 1


def test_real_bd_dep_tree_shape_has_three_level_parent_chain_and_blocks_edge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    binary = os.environ.get("ATM_TEST_BD")
    assert binary, "ATM_TEST_BD must name the pinned embedded bd binary"
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / ".config"))

    def bd(*args: str) -> str:
        return subprocess.run(
            [binary, *args],
            cwd=tmp_path,
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
            stdin=subprocess.DEVNULL,
        ).stdout

    bd("init", "--prefix", "tst", "--non-interactive", "--quiet")
    bd("create", "root", "--id", "tst-root", "--type", "epic", "--quiet")
    middle = json.loads(bd("create", "middle", "--parent", "tst-root", "--type", "epic", "--quiet", "--json"))["id"]
    task = json.loads(bd("create", "task", "--parent", middle, "--type", "task", "--quiet", "--json"))["id"]
    child = json.loads(bd("create", "child", "--parent", task, "--type", "task", "--quiet", "--json"))["id"]
    bd("create", "blocker", "--id", "tst-blocker", "--type", "task", "--quiet")
    bd("dep", "add", task, "tst-blocker", "--type", "blocks", "--quiet")

    # The explicit max depth covers the full ancestor chain; dep tree returns ancestors, not children.
    rows = json.loads(bd("dep", "tree", task, "--max-depth", "50", "--json"))
    rows_by_id = {row["id"]: row for row in rows}
    assert rows[0]["issue_type"] == "task"
    assert rows_by_id["tst-root"]["parent_id"] == middle
    assert rows_by_id["tst-root"]["edge_from_parent"] == "parent-child"
    assert rows_by_id[middle]["parent_id"] == task
    assert rows_by_id[middle]["edge_from_parent"] == "parent-child"
    assert rows_by_id["tst-blocker"]["edge_from_parent"] == "blocks"
    assert child not in rows_by_id
