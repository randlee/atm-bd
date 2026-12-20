import json
import subprocess
from types import SimpleNamespace

import pytest
from atm_bd import cli


def test_cancel_reads_phase_once_and_preserves_root_and_report(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "_config", lambda phase, cwd: (SimpleNamespace(phase=phase), tmp_path))
    monkeypatch.setattr(cli.phase, "_raw", lambda path: {"root": "p-root"})
    rows = [
        {"id": "p-root", "status": "open"},
        {"id": "p-work", "status": "in_progress"},
        {"id": "p-done", "status": "closed"},
        {"id": "p-report", "status": "open", "metadata": {"action": "phase_report"}},
    ]
    calls = []

    def runner(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, json.dumps(rows) if "list" in args else "[]", "")

    cli.cancel("p", "obsolete", cwd=tmp_path, runner=runner)
    assert len(calls) == 2
    assert calls[0] == ["bd", "--readonly", "list", "-l", "phase-p", "--exclude-label", "anchor", "-n", "0", "--json"]
    assert calls[1] == ["bd", "close", "p-work", "--reason", "Cancelled: obsolete", "--json"]


def test_cancel_without_report_refuses_before_closing(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "_config", lambda phase, cwd: (SimpleNamespace(phase=phase), tmp_path))
    monkeypatch.setattr(cli.phase, "_raw", lambda path: {"root": "p-root"})
    calls = []

    def runner(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, json.dumps([{"id": "p-work", "status": "open"}]), "")

    with pytest.raises(cli.CommandFailure, match="PHASE_REPORT_MISSING"):
        cli.cancel("p", "obsolete", cwd=tmp_path, runner=runner)
    assert len(calls) == 1 and "list" in calls[0]
