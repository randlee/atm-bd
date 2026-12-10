from __future__ import annotations

import pytest
from atm_bd_types import Hook

from .hook_support import FakeBd, bead, load, refused, reply_json, request, setup_phase


def invoke(
    tmp_path,
    hook,
    *,
    caller="dev",
    target=None,
    row=None,
    rows=None,
    fail=False,
    configured=True,
):
    if configured:
        setup_phase(tmp_path)
    else:
        (tmp_path / ".atm-bd").mkdir(exist_ok=True)
    records = rows or {"t1": [row or bead("stage:dev")]}
    runner = FakeBd(records, {"t1"} if fail else set())
    raw = request(hook, caller=caller, assignee=target)
    task_hook = load("atm-bd-task-start-hook-impl.py")
    kind = Hook.TASK_ASSIGN if hook == "task.assign" else Hook.TASK_START
    return reply_json(task_hook, raw, tmp_path, runner, kind), runner


@pytest.mark.parametrize(
    "hook,caller,target",
    [("task.start", "dev", None), ("task.assign", "lead", "dev")],
)
def test_start_and_assign_accept_the_bead_assignee(hook, caller, target, tmp_path):
    reply, runner = invoke(tmp_path, hook, caller=caller, target=target)
    assert reply["result"] == "pass-through"
    assert runner.calls == [["bd", "show", "t1", "--json"]]


@pytest.mark.parametrize(
    "hook,caller,target",
    [
        ("task.start", "qa", None),
        ("task.assign", "lead", "qa"),
        ("task.assign", "lead", None),
    ],
)
def test_start_and_assign_refuse_a_different_or_missing_assignee(
    hook, caller, target, tmp_path
):
    reply, _ = invoke(tmp_path, hook, caller=caller, target=target)
    refused(reply, "TASK_NOT_ASSIGNEE")


@pytest.mark.parametrize("change", ["phase", "config", "stage"])
def test_start_and_assign_skip_non_phase_tasks(change, tmp_path):
    row = bead("stage:dev")
    configured = True
    if change == "phase":
        row["metadata"]["phase"] = "other"
    elif change == "config":
        configured = False
    else:
        row["labels"] = ["phase:lite"]
        configured = True
    reply, _ = invoke(tmp_path, "task.start", row=row, configured=configured)
    assert reply["result"] == "not-applicable"


@pytest.mark.parametrize("raw", ["bd-error", "bad-json"])
def test_start_and_assign_refuse_unreadable_bead(raw, tmp_path):
    setup_phase(tmp_path)
    value = {"t1": []} if raw == "bd-error" else {"t1": "not-json"}
    runner = FakeBd(value, {"t1"} if raw == "bd-error" else set())
    reply = reply_json(
        load("atm-bd-task-start-hook-impl.py"), request("task.start"), tmp_path, runner
    )
    refused(reply, "CACHE_UNAVAILABLE")


def test_assign_entrypoint_delegates_to_start_with_assign_hook(monkeypatch, capsys):
    import runpy

    from .hook_support import SCRIPTS

    execute = runpy.run_path
    calls = []
    monkeypatch.setattr(
        runpy, "run_path", lambda *_: {"run": lambda **kw: calls.append(kw) or "ok"}
    )
    execute(str(SCRIPTS / "atm-bd-task-assign-hook-impl.py"), run_name="__main__")
    assert calls == [{"hook": Hook.TASK_ASSIGN}]
    assert capsys.readouterr().out == "ok\n"
