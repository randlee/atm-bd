"""Deterministic coverage for the two task.close H8 outcomes."""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

from atm_bd_types import Hook

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "atm-bd-task-hook-impl.py"


def load_hook():
    spec = importlib.util.spec_from_file_location("lite_h8_close", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def request(outcome: str = "completed") -> str:
    return json.dumps({
        "schema_version": "1.0.0", "hook": "task.close", "team": "team",
        "phase": "lite", "caller": {"identity": "dev", "team": "team", "host": None},
        "custom": {}, "request": {
            "home_dir": "/home/dev", "current_dir": "/repo", "caller_identity": "dev",
            "caller_team": "team", "to": {"agent": "dev"},
            "message_source": {"Inline": "done"}, "requires_ack": False,
            "task_id": "closed-bead", "task_op": {"op": "close", "outcome": outcome},
            "dry_run": False,
        },
    })


def result(stdout: str, returncode: int = 0, stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


def setup_phase(monkeypatch, tmp_path):
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd" / "phase-lite.toml").write_text(
        'phase = "lite"\nteam = "team"\nphase-lead = "lead"\n'
        '[plugin]\nprofile = "atm-bd-lite"\n', encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)


def test_completed_close_rejects_bead_not_closed(monkeypatch, tmp_path) -> None:
    setup_phase(monkeypatch, tmp_path)
    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs))
        return result('[{"status":"in_progress"}]')

    reply = load_hook().hook(request(), run)
    wire = json.loads(reply.to_json(Hook.TASK_CLOSE))
    assert wire["result"] == "refused"
    assert wire["message"].startswith("BEAD_NOT_CLOSED:")
    assert calls[0][0] == ["bd", "show", "closed-bead", "--json"]
    assert calls[0][1]["timeout"] <= 2.5


def test_non_completed_close_passes_through(monkeypatch, tmp_path) -> None:
    setup_phase(monkeypatch, tmp_path)
    calls = []
    reply = load_hook().hook(request("refused"), lambda args, **kwargs: calls.append(args))
    assert "pass-through" in reply.to_json(Hook.TASK_CLOSE)
    assert calls == []


def test_completed_close_of_closed_bead_passes_when_ready_lookup_fails(monkeypatch, tmp_path) -> None:
    setup_phase(monkeypatch, tmp_path)
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        if args[:2] == ["bd", "show"]:
            return result('[{"status":"closed"}]')
        return result("database busy", returncode=1)

    reply = load_hook().hook(request(), run)
    assert "pass-through" in reply.to_json(Hook.TASK_CLOSE)
    assert calls == [["bd", "show", "closed-bead", "--json"], ["bd", "ready", "--json"]]
