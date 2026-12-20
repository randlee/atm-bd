"""The ATM collector, driven by a fake runner with fixed outputs."""

from __future__ import annotations

import json
from pathlib import Path

from atm_bd.collectors import atm
from atm_bd.orchestration.command import Output

TASK = {"task_id": "t1", "status": "open"}


def runner(task_out="[]", cron_out=None, calls=None):
    cron_out = cron_out or {}

    def run(argv, *, cwd, env, timeout_s):
        if calls is not None:
            calls.append((tuple(argv), env["ATM_TEAM"], env["ATM_IDENTITY"]))
        if isinstance(task_out, Output) and argv[1] == "task":
            return task_out
        out = task_out if argv[1] == "task" else cron_out.get(argv[4], "[]")
        return Output(0, out)

    return run


def test_tasks_and_running():
    result = atm.collect(
        "l", "atm-bd", "ab-lead", Path("."), runner(json.dumps([TASK]), {"l-queues": '[{"active": true}]'})
    )
    assert result.failure is None and result.data == {"tasks": [TASK], "cron": "running"}


def test_tasks_and_stopped():
    result = atm.collect("l", "atm-bd", "ab-lead", Path("."), runner(json.dumps([TASK]), {"l": '[{"active": false}]'}))
    assert result.data == {"tasks": [TASK], "cron": "stopped"}


def test_timeout():
    result = atm.collect("l", "t", "a", Path("."), runner(Output(None, "", "timed out after 10s")))
    assert result.data is None and "timed out after 10s" in result.failure.error
    assert result.failure.fix.startswith("run atm doctor, then rerun")


def test_daemon_refused():
    result = atm.collect("l", "t", "a", Path("."), runner(Output(1, "", "daemon refused")))
    assert "daemon refused" in result.failure.error and result.failure.fix.startswith("run atm doctor, then rerun")


def test_bad_json_and_missing_task_id():
    assert "invalid JSON" in atm.collect("l", "t", "a", Path("."), runner("{nope")).failure.error
    assert "task_id" in atm.collect("l", "t", "a", Path("."), runner('[{"status": "open"}]')).failure.error


def test_identity_from_arguments_not_env(monkeypatch):
    monkeypatch.setenv("ATM_TEAM", "other-team")
    monkeypatch.setenv("ATM_IDENTITY", "other-agent")
    calls = []
    atm.collect("l", "atm-bd", "ab-lead", Path("."), runner(calls=calls))
    assert calls[0][0][-4:] == ("--team", "atm-bd", "--as", "ab-lead")
    assert {call[1:] for call in calls} == {("atm-bd", "ab-lead")} and len(calls) == 3
