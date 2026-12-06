"""H8 close-hook branches with controlled bd and ATM command results."""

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


def request() -> str:
    return json.dumps({
        "schema_version": "1.0.0", "hook": "task.close", "team": "team",
        "phase": "lite", "caller": {"identity": "dev", "team": "team", "host": None},
        "custom": {}, "request": {
            "home_dir": "/home/dev", "current_dir": "/repo", "caller_identity": "dev",
            "caller_team": "team", "to": {"agent": "dev"},
            "message_source": {"Inline": "done"}, "requires_ack": False,
            "task_id": "closed-bead", "task_op": {"op": "close", "outcome": "completed"},
            "dry_run": False,
        },
    })


def result(stdout: str) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], 0, stdout, "")


def test_unclosed_bead_is_rejected_without_ready_lookup() -> None:
    calls = []

    def run(args, **_kwargs):
        calls.append(args)
        return result('[{"status":"in_progress"}]')

    reply = load_hook().hook(request(), run)
    wire = json.loads(reply.to_json(Hook.TASK_CLOSE))
    assert wire["result"] == "refused"
    assert wire["message"].startswith("BEAD_NOT_CLOSED:")
    assert calls == [["bd", "show", "closed-bead", "--json"]]


def test_closed_bead_dispatches_one_ready_bead_to_its_assignee() -> None:
    calls = []

    def run(args, **_kwargs):
        calls.append(args)
        if args[:2] == ["bd", "show"]:
            return result('[{"status":"closed"}]')
        if args[:2] == ["bd", "ready"]:
            return result('[{"id":"next-bead","assignee":"dev"}]')
        return result("")

    reply = load_hook().hook(request(), run)
    assert "pass-through" in reply.to_json(None)
    assert calls == [
        ["bd", "show", "closed-bead", "--json"],
        ["bd", "ready", "--json", "--assignee", "dev", "-n", "1"],
        ["atm", "task", "assign", "dev", "next-bead", "--task-id", "next-bead", "--as", "dev"],
    ]
