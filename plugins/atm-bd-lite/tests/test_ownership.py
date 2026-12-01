"""Deterministic ownership checks over controlled bd JSON and a real fixture."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
from pathlib import Path

import pytest
from atm_bd_types import ErrorId, HookRequest, Refusal, Stage, Status
from atm_bd_types._native import _bead, _phase_file

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "plugins/atm-bd-lite/scripts/atm-bd-task-hook.py"
TEMPLATES = [(f"/r/t/{name}.j2", "/r/t", b"ok") for name in ("refuse", "dev-close", "qa-pass", "qa-findings", "land-close")]
TASK_ROW = {"id": "task", "issue_type": "task"}
MIDDLE_ROW = {"id": "middle", "parent_id": "task", "edge_from_parent": "parent-child"}
ROOT_ROW = {"id": "phase-root", "parent_id": "middle", "edge_from_parent": "parent-child"}


def load_hook():
    spec = importlib.util.spec_from_file_location("lite_close_hook", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def request() -> HookRequest:
    body = {
        "schema_version": "1.0.0",
        "hook": "task.close",
        "team": "t",
        "phase": "bo",
        "caller": {"identity": "qa", "team": "t", "host": None},
        "custom": {},
        "request": {
            "home_dir": "/h",
            "current_dir": "/r",
            "caller_identity": "qa",
            "caller_team": "t",
            "to": None,
            "message_source": {"Inline": ""},
            "requires_ack": False,
            "task_id": "task",
            "task_op": None,
            "dry_run": False,
        },
    }
    parsed = HookRequest.parse(json.dumps(body))
    assert isinstance(parsed, HookRequest), parsed
    return parsed


class FakePhases:
    def __init__(self, *, root: str | None = "phase-root", refusal: Refusal | None = None):
        self.root = root
        self.refusal = refusal

    def load(self, _path: str, profile: str):
        assert profile == "lite"
        if self.refusal is not None:
            return self.refusal
        keys = [] if self.root is None else [("root", self.root)]
        return _phase_file("lite", "lead", TEMPLATES, keys)


class FakeBeads:
    def __init__(self):
        self.calls: list[str] = []

    def show(self, bead_id: str):
        self.calls.append(bead_id)
        return _bead("task", Status.OPEN, Stage.DEV, "qa")


def setup_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / ".beads").mkdir()
    monkeypatch.chdir(tmp_path)


def completed(rows: list[dict]):
    return subprocess.CompletedProcess(["bd", "dep", "tree"], 0, json.dumps(rows), "")


def fake_bd(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, result):
    module = load_hook()
    calls: list[dict] = []

    def run(args, **kwargs):
        calls.append({"args": args, **kwargs})
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(module.subprocess, "run", run)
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
    assert beads.calls == []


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
def test_missing_or_undeclared_profile_is_not_applicable_before_bd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, profile_line: str
) -> None:
    setup_repo(tmp_path, monkeypatch)
    phase_path = tmp_path / ".atm-bd/phase-bo.toml"
    phase_path.parent.mkdir()
    phase_path.write_text(profile_line, encoding="utf-8")
    module, calls = fake_bd(monkeypatch, tmp_path, completed([TASK_ROW]))
    phases = FakePhases(refusal=Refusal(ErrorId.PROFILE_MISMATCH, path=str(phase_path), profile="lite"))

    reply = module.hook(request(), FakeBeads(), phases)

    assert "not-applicable" in reply.to_json(None)
    assert calls == []



def test_declared_profile_mismatch_is_refused_before_bd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    setup_repo(tmp_path, monkeypatch)
    phase_path = tmp_path / ".atm-bd/phase-bo.toml"
    phase_path.parent.mkdir()
    phase_path.write_text('profile = "lite"\n', encoding="utf-8")
    module, calls = fake_bd(monkeypatch, tmp_path, completed([TASK_ROW]))
    phases = FakePhases(refusal=Refusal(ErrorId.PROFILE_MISMATCH, path=str(phase_path), profile="lite"))

    reply = module.hook(request(), FakeBeads(), phases)

    assert "PROFILE_MISMATCH" in reply.to_json(None)
    assert calls == []


def test_phase_file_read_failure_precedes_bd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    setup_repo(tmp_path, monkeypatch)
    module, calls = fake_bd(monkeypatch, tmp_path, completed([TASK_ROW]))
    phases = FakePhases(refusal=Refusal(ErrorId.PHASE_UNREADABLE, path="phase-bo.toml"))

    reply = module.hook(request(), FakeBeads(), phases)

    assert "PHASE_UNREADABLE" in reply.to_json(None)
    assert calls == []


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
