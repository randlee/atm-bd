"""The ATM collector, driven by a fake runner with fixed outputs."""
from __future__ import annotations

import json
from pathlib import Path

from atm_bd.collectors import atm
from atm_bd.orchestration.command import Output
from atm_bd.orchestration.result import CommandFailed, Err, Ok, Timeout

TASK = {"task_id": "t1", "status": "open"}


def runner(task_out="[]", cron_out=None, calls=None):
    cron_out = cron_out or {}

    def run(argv, fix, *, cwd, env, timeout_s):
        if calls is not None:
            calls.append((tuple(argv), env["ATM_TEAM"], env["ATM_IDENTITY"]))
        if isinstance(task_out, Err) and argv[1] == "task":
            return task_out
        out = task_out if argv[1] == "task" else cron_out.get(argv[4], "[]")
        return Ok(Output(0, out))
    return run


def test_tasks_and_running():
    result = atm.collect("l", "atm-bd", "ab-lead", Path("."), runner(json.dumps([TASK]), {"l-queues": '[{"active": true}]'}))
    assert result.failure is None and result.data == {"tasks": [TASK], "cron": "running"}


def test_tasks_and_stopped():
    result = atm.collect("l", "atm-bd", "ab-lead", Path("."), runner(json.dumps([TASK]), {"l": '[{"active": false}]'}))
    assert result.data == {"tasks": [TASK], "cron": "stopped"}


def test_timeout():
    result = atm.collect("l", "t", "a", Path("."), runner(Err(Timeout("timeout", ("atm",), 10, "f"))))
    assert result.data is None and "timeout" in result.failure.error
    assert result.failure.fix.startswith("run atm doctor, then rerun")


def test_daemon_refused():
    result = atm.collect("l", "t", "a", Path("."), runner(Err(CommandFailed("command_failed", ("atm",), 1, "daemon refused", "f"))))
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
