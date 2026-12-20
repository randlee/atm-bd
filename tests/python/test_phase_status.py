"""phase_status driven by a fake runner returning fixed JSON; no bd, no atm, no timing."""
from __future__ import annotations

import json
from pathlib import Path

from atm_bd.orchestration import phase_status
from atm_bd.orchestration.command import Output
from atm_bd.orchestration.result import CommandFailed, Err, Ok

ROOT = "abd-phase-k"
CLOSED_ROOT = {"id": ROOT, "status": "closed", "labels": ["phase-k"], "title": "Phase k", "closed_at": "2026-12-20T12:21:11Z",
               "close_reason": "phase k complete: #601 17f77120, report #604"}
CLOSED_ROWS = [CLOSED_ROOT,
               {"id": "k-1", "status": "closed", "labels": ["phase-k", "stage:sprint"], "close_reason": "done"},
               {"id": "k-2", "status": "closed", "labels": ["phase-k", "stage:finding"], "close_reason": "fix k-3"},
               {"id": "k-3", "status": "closed", "labels": ["phase-k", "stage:fix"], "close_reason": "cancelled: invalid"}]


def runner(responses):
    def run(argv, fix, **_):
        value = responses[" ".join(argv[:3]) if argv[0] == "bd" else " ".join(argv[:5])]
        return value if isinstance(value, Err) else Ok(Output(0, json.dumps(value)))
    return run


def fail(argv, stderr):
    return Err(CommandFailed("command_failed", tuple(argv), 1, stderr, "retry"))


def closed(active=False):
    return {"bd --readonly show": [CLOSED_ROOT], "bd --readonly list": CLOSED_ROWS,
            "atm cron list --phase k": [{"phase": "k", "active": active}], "atm cron list --phase k-queues": []}


def test_closed():
    status = phase_status.read(ROOT, "k", Path("."), [{"id": "k-9"}], runner(closed()))
    assert status["counts"] == {"sprints": 1, "closed": 2, "cancelled": 1, "findings": 1}
    assert status["cron"] == "stopped"
    assert phase_status.render(status) == ("phase k is closed (closed 2026-12-20T12:21:11Z)\ntitle: Phase k\nclose reason: phase k complete: #601 17f77120, report #604\nsprints done 1; beads closed 2, cancelled 1; findings 1\nstill open: k-9", 0)


def test_closed_cron_running():
    text, code = phase_status.render(phase_status.read(ROOT, "k", Path("."), [], runner(closed(active=True))))
    assert code == 0 and text.endswith("still open: none\nhooks/cron still active: atm-bd stop --phase k")
    assert "restore" not in text and "reopen" not in text


def test_missing():
    run = runner({"bd --readonly show": fail(["bd"], "Issue abd-phase-zz not found")})
    status = phase_status.read("abd-phase-zz", "zz", Path("."), [], run)
    assert phase_status.render(status) == (
        "phase zz has no root bead abd-phase-zz: pour it, or restore it if it was removed", 2)


def test_unlabeled():
    run = runner({"bd --readonly show": [{"id": ROOT, "status": "open", "labels": []}]})
    assert phase_status.render(phase_status.read(ROOT, "k", Path("."), [], run)) == (
        "root abd-phase-k lacks label phase-k: run bd update abd-phase-k --add-label phase-k", 2)


def test_open_stopped():
    run = runner({"atm cron list --phase k": [{"active": False}], "atm cron list --phase k-queues": []})
    assert phase_status.cron_state("k", Path("."), run) == ("stopped", [])
    assert phase_status.stopped_line("k") == "phase k is stopped: nothing will be dispatched; atm-bd start --phase k"


def test_bd_failure():
    run = runner({"bd --readonly show": fail(["bd", "show"], "failed to open database: i/o timeout")})
    status = phase_status.read(ROOT, "k", Path("."), [], run)
    assert status["root_state"] == "unknown" and status["failures"][0]["source"] == "bd show"
    assert set(status["failures"][0]) == {"source", "error", "fix"}
    text, code = phase_status.render(status)
    assert code == 2 and "i/o timeout" in text
