"""Deterministic coverage for the two task.close H8 outcomes."""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest
from atm_bd_types import Hook

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "atm-bd-task-hook-impl.py"


def load_hook():
    spec = importlib.util.spec_from_file_location("lite_h8_close", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def request(outcome: str = "completed") -> str:
    return json.dumps(
        {
            "schema_version": "1.0.0",
            "hook": "task.close",
            "team": "team",
            "phase": "lite",
            "caller": {"identity": "dev", "team": "team", "host": None},
            "custom": {},
            "request": {
                "home_dir": "/home/dev",
                "current_dir": "/repo",
                "caller_identity": "dev",
                "caller_team": "team",
                "to": {"agent": "dev"},
                "message_source": {"Inline": "done"},
                "requires_ack": False,
                "task_id": "closed-bead",
                "task_op": {"op": "close", "outcome": outcome},
                "dry_run": False,
            },
        }
    )


def result(
    stdout: str, returncode: int = 0, stderr: str = ""
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


def setup_phase(monkeypatch, tmp_path):
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd" / "phase-lite.toml").write_text(
        'phase = "lite"\nteam = "team"\nphase-lead = "lead"\n[plugin]\nprofile = "atm-bd-lite"\nroot = "phase-root"\nrepo = "owner/repo"\n',
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)


def test_completed_close_rejects_bead_not_closed(monkeypatch, tmp_path) -> None:
    setup_phase(monkeypatch, tmp_path)
    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs))
        return result('[{"status":"in_progress"}]')

    reply = load_hook().hook(request(), run, lambda: 0.0)
    wire = json.loads(reply.to_json(Hook.TASK_CLOSE))
    assert wire["result"] == "refused"
    assert wire["message"].startswith("BEAD_NOT_CLOSED:")
    assert calls[0][0] == ["bd", "show", "closed-bead", "--json"]
    assert calls[0][1]["timeout"] == 1.5


def test_non_completed_close_passes_through(monkeypatch, tmp_path) -> None:
    setup_phase(monkeypatch, tmp_path)
    calls = []
    reply = load_hook().hook(
        request("refused"), lambda args, **kwargs: calls.append(args), lambda: 0.0
    )
    assert "pass-through" in reply.to_json(Hook.TASK_CLOSE)
    assert calls == []


def test_completed_close_of_closed_bead_passes_when_ready_lookup_fails(
    monkeypatch, tmp_path
) -> None:
    setup_phase(monkeypatch, tmp_path)
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        if args[:2] == ["bd", "show"]:
            return result('[{"status":"closed"}]')
        return result("database busy", returncode=1)

    reply = load_hook().hook(request(), run, lambda: 0.0)
    assert "pass-through" in reply.to_json(Hook.TASK_CLOSE)
    assert calls == [["bd", "show", "closed-bead", "--json"], ["bd", "ready", "--json"]]


def test_unverified_close_is_refused_with_retry_remedy(monkeypatch, tmp_path) -> None:
    setup_phase(monkeypatch, tmp_path)

    def run(_args, **_kwargs):
        raise subprocess.TimeoutExpired("bd show", 1.5)

    reply = load_hook().hook(request(), run, lambda: 0.0)
    wire = json.loads(reply.to_json(Hook.TASK_CLOSE))
    assert wire["result"] == "refused"
    assert wire["message"].startswith("CACHE_UNAVAILABLE:")
    assert "Retry the close hook" in wire["message"]


def test_bead_lookup_failure_is_refused_with_retry_remedy(
    monkeypatch, tmp_path
) -> None:
    setup_phase(monkeypatch, tmp_path)
    reply = load_hook().hook(
        request(),
        lambda _args, **_kwargs: result("database unavailable", 1),
        lambda: 0.0,
    )
    wire = json.loads(reply.to_json(Hook.TASK_CLOSE))
    assert wire["result"] == "refused"
    assert wire["message"].startswith("CACHE_UNAVAILABLE:")
    assert "Retry the close hook" in wire["message"]


def test_bad_bead_json_is_refused_with_retry_remedy(monkeypatch, tmp_path) -> None:
    setup_phase(monkeypatch, tmp_path)
    reply = load_hook().hook(
        request(), lambda _args, **_kwargs: result("not json"), lambda: 0.0
    )
    wire = json.loads(reply.to_json(Hook.TASK_CLOSE))
    assert wire["result"] == "refused"
    assert wire["message"].startswith("CACHE_UNAVAILABLE:")
    assert "Retry the close hook" in wire["message"]


def test_missing_bead_is_not_applicable(monkeypatch, tmp_path) -> None:
    setup_phase(monkeypatch, tmp_path)
    reply = load_hook().hook(
        request(),
        lambda _args, **_kwargs: result("No issue found matching closed-bead", 1),
        lambda: 0.0,
    )
    assert reply.to_json(Hook.TASK_CLOSE).startswith('{"result":"not-applicable"')


@pytest.mark.parametrize(
    ("stage", "template"),
    [
        ("dev", "dev.xml.j2"),
        ("fix", "dev.xml.j2"),
        ("qa", "qa.xml.j2"),
        ("land", "land.xml.j2"),
    ],
)
def test_closed_bead_returns_stage_template_assignment_action(
    monkeypatch, tmp_path, stage, template
) -> None:
    setup_phase(monkeypatch, tmp_path)
    calls = []

    def run(args, **_kwargs):
        calls.append(args)
        if args[:2] == ["bd", "show"]:
            return result('[{"status":"closed"}]')
        if args[:2] == ["bd", "ready"]:
            return result(
                json.dumps(
                    [
                        {
                            "id": "next-bead",
                            "assignee": "dev",
                            "labels": [f"stage:{stage}"],
                            "parent": "phase-root",
                            "metadata": {
                                "worktree": "/tmp/next-bead",
                                "base_commit": "0123456789abcdef0123456789abcdef01234567",
                                "pr": 1,
                                "branch": "feature/next",
                                "head": "0123456789abcdef0123456789abcdef01234567",
                            },
                        }
                    ]
                )
            )

    reply = load_hook().hook(request(), run, lambda: 0.0)
    wire = json.loads(reply)
    assert wire["result"] == "handled"
    action = wire["atm-action"][0]
    assert action["command"] == "task.assign"
    assert action["as"] == "lead"
    assert action["request"]["task_id"] == "next-bead"
    source = action["request"]["message_source"]["Template"]
    assert source["canonical_template_path"].endswith(f"/templates/{template}")
    assert source["var_file_values"]["task_id"] == "next-bead"
    assert calls == [
        ["bd", "show", "closed-bead", "--json"],
        ["bd", "ready", "--json"],
    ]


def test_ready_pick_skips_wrong_assignee_and_out_of_phase(
    monkeypatch, tmp_path
) -> None:
    setup_phase(monkeypatch, tmp_path)
    calls = []

    def run(args, **_kwargs):
        calls.append(args)
        if args[:2] == ["bd", "show"] and args[2] == "another-root":
            return result('[{"parent":"outside-root"}]')
        if args[:2] == ["bd", "show"]:
            return result('[{"status":"closed"}]')
        if args[:2] == ["bd", "ready"]:
            return result(
                json.dumps(
                    [
                        {"id": "other-agent", "assignee": "qa", "parent": "phase-root"},
                        {"id": "outside", "assignee": "dev", "parent": "another-root"},
                        {
                            "id": "next-bead",
                            "title": "next",
                            "assignee": "dev",
                            "labels": ["stage:dev"],
                            "parent": "phase-child",
                            "metadata": {
                                "worktree": "/tmp/next-bead",
                                "base_commit": "0123456789abcdef0123456789abcdef01234567",
                            },
                        },
                        {"id": "phase-child", "parent": "phase-root"},
                    ]
                )
            )
        return result("")

    reply = load_hook().hook(request(), run, lambda: 0.0)
    wire = json.loads(reply)
    assert wire["result"] == "handled"
    assert wire["atm-action"][0]["command"] == "task.assign"
    assert wire["atm-action"][0]["request"]["task_id"] == "next-bead"
    assert calls == [
        ["bd", "show", "closed-bead", "--json"],
        ["bd", "ready", "--json"],
        ["bd", "show", "another-root", "--json"],
        ["bd", "show", "outside-root", "--json"],
    ]


def test_ready_pick_skips_when_no_matching_phase_bead(monkeypatch, tmp_path) -> None:
    setup_phase(monkeypatch, tmp_path)
    calls = []

    def run(args, **_kwargs):
        calls.append(args)
        if args[:2] == ["bd", "show"]:
            return result('[{"status":"closed"}]')
        return result(
            json.dumps(
                [{"id": "other-agent", "assignee": "qa", "parent": "phase-root"}]
            )
        )

    reply = load_hook().hook(request(), run, lambda: 0.0)
    assert "pass-through" in reply.to_json(Hook.TASK_CLOSE)
    assert calls == [["bd", "show", "closed-bead", "--json"], ["bd", "ready", "--json"]]
