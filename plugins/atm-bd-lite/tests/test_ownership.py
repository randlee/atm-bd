"""Deterministic ownership decisions over controlled bd JSON."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
from pathlib import Path

import pytest
from atm_bd_types import HookRequest, Refusal, Stage, Status
from atm_bd_types._native import _bead, _phase_file

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "plugins/atm-bd-lite/scripts/atm-bd-task-hook.py"
TEMPLATES = [(f"/r/t/{name}.j2", "/r/t", b"ok") for name in ("refuse", "dev-close", "qa-pass", "qa-findings", "land-close")]


def load_hook():
    spec = importlib.util.spec_from_file_location("lite_close_hook", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def request() -> HookRequest:
    body = {"schema_version": "1.0.0", "hook": "task.close", "team": "t", "phase": "bo",
            "caller": {"identity": "qa", "team": "t", "host": None}, "custom": {},
            "request": {"home_dir": "/h", "current_dir": "/r", "caller_identity": "qa", "caller_team": "t",
                        "to": None, "message_source": {"Inline": ""}, "requires_ack": False,
                        "task_id": "task", "task_op": None, "dry_run": False}}
    parsed = HookRequest.parse(json.dumps(body))
    assert isinstance(parsed, HookRequest), parsed
    return parsed


class FakeRequest:
    is_phase_task = lambda self: True
    phase_config_path = ".atm-bd/phase-bo.toml"


class FakePhases:
    def load(self, _path, profile):
        assert profile == "lite"
        return _phase_file("lite", "lead", TEMPLATES, [("root", "phase-root")])


class FakeBeads:
    def __init__(self, row):
        self.row = row
        self.calls = []

    def show(self, bead_id):
        self.calls.append(bead_id)
        return _bead("task", Status.OPEN, Stage.DEV, "qa")


@pytest.mark.parametrize(("rows", "expected"), [
    ([{"id": "task", "issue_type": "task"}, {"id": "phase-root", "parent_id": "task", "edge_from_parent": "parent-child"}], None),
    ([{"id": "task", "issue_type": "task"}], "not-applicable"),
    ([{"id": "task", "issue_type": "task"}, {"id": "blocker", "parent_id": "task", "edge_from_parent": "blocks"},
      {"id": "phase-root", "parent_id": "blocker", "edge_from_parent": "parent-child"}], "not-applicable"),
    ([{"id": "task", "issue_type": "epic"}], "not-applicable"),
])
def test_ownership_uses_only_parent_child_rows(monkeypatch, rows, expected):
    monkeypatch.setattr(load_hook().subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a[0], 0, json.dumps(rows), ""))
    module = load_hook()
    beads = FakeBeads(rows[0])
    reply = module.hook(request(), beads, FakePhases())
    if expected == "not-applicable":
        assert "not-applicable" in reply.to_json(None)
        assert beads.calls == ([] if rows[0]["issue_type"] != "task" else ["task"])
    else:
        assert isinstance(reply, Refusal) or "refused" in reply.to_json(None)
        assert "BEAD_NOT_READY" in reply.to_json(None)


def test_bd_failure_is_refused(monkeypatch):
    module = load_hook()
    def fail(*_args, **_kwargs):
        raise subprocess.CalledProcessError(1, ["bd", "dep", "tree"])
    monkeypatch.setattr(module.subprocess, "run", fail)
    reply = module.hook(request(), FakeBeads([]), FakePhases())
    assert "CACHE_UNAVAILABLE" in reply.to_json(None)


def test_real_bd_dep_tree_shape(tmp_path: Path, monkeypatch):
    binary = os.environ.get("ATM_TEST_BD")
    if not binary:
        pytest.skip("ATM_TEST_BD is not configured")
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    def bd(*args):
        return subprocess.run([binary, *args], cwd=tmp_path, check=True, capture_output=True,
                              text=True, timeout=30, stdin=subprocess.DEVNULL).stdout
    bd("init", "--prefix", "tst", "--non-interactive", "--quiet")
    bd("create", "parent", "--id", "tst-parent", "--type", "epic", "--quiet")
    child = json.loads(bd("create", "child", "--parent", "tst-parent", "--type", "task", "--quiet", "--json"))["id"]
    rows = json.loads(bd("dep", "tree", child, "--json"))
    assert rows[0]["issue_type"] == "task"
    parent = next(row for row in rows[1:] if row["id"] == "tst-parent")
    assert parent["parent_id"] == child and parent["edge_from_parent"] == "parent-child"
