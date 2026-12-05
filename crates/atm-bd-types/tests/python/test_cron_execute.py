"""Deterministic cron action delivery and gate-hold deduplication tests."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from atm_bd.cron_execute import execute
from atm_bd_types import Assign, AssignVars, Report


def test_gate_hold_is_sent_every_tick_without_state(monkeypatch, tmp_path: Path) -> None:
    calls = []
    monkeypatch.setattr(
        subprocess, "run", lambda args, **kw: calls.append((args, kw["input"])) or subprocess.CompletedProcess(args, 0)
    )
    gate = Report("dispatch-gate:dev:1", "lead", "dev", "lite: Problem: wave-2 blocked due to missing branch")
    state = tmp_path / "state"
    execute([gate], tmp_path, tmp_path, state, "lead", "team")
    execute([gate], tmp_path, tmp_path, state, "lead", "team")
    assert len(calls) == 2
    assert all(call[0][2] == "lead@team" for call in calls)
    assert not state.exists()


def test_only_successful_actions_are_deduplicated(monkeypatch, tmp_path: Path) -> None:
    calls = []
    outcomes = iter([1, 0, 0])

    def run(args, **kwargs):
        calls.append(args)
        code = next(outcomes)
        return subprocess.CompletedProcess(args, code, "", "failure" if code else "")

    monkeypatch.setattr(subprocess, "run", run)
    action = Assign("assign:one", "dev", "one", "templates/dev.xml.j2", AssignVars("one", "lite", "lite", None))
    state = tmp_path / "state"
    with pytest.raises(RuntimeError, match="failure"):
        execute([action], tmp_path, tmp_path, state, "lead", "team")
    execute([action], tmp_path, tmp_path, state, "lead", "team")
    execute([action], tmp_path, tmp_path, state, "lead", "team")
    assert len(calls) == 2
    execute([], tmp_path, tmp_path, state, "lead", "team")
    execute([action], tmp_path, tmp_path, state, "lead", "team")
    assert len(calls) == 3
