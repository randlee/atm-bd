from datetime import UTC, datetime, timedelta

from atm_bd import command as run_command
from atm_bd.command import Ok, Output
from atm_bd.nag import nag_closed_tasks


def test_nags_dedupe_escalate_once_and_stop_when_task_closes():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    now = [start]
    mailbox = []
    calls = []

    def runner(args, *, identity="cron", team=None):
        calls.append(args)
        if args[0] == "send":
            as_index = args.index("--as") if "--as" in args else None
            acting = args[as_index + 1] if as_index is not None else identity
            if "@" in identity or "@" in acting or (as_index is not None and acting != identity):
                raise RuntimeError("ATM refused invalid or mismatched sender identity")
            assert team == "team" if as_index is not None else True
            mailbox.append((args[1], args[2], args[args.index("--task-id") + 1], now[0]))
            return {}
        target, task, key = args[1], args[args.index("--task") + 1], args[args.index("--contains") + 1]
        threshold = datetime.fromisoformat(args[args.index("--since") + 1]) if "--since" in args else None
        return {
            "rows": [
                m
                for m in mailbox
                if m[0] == target and m[2] == task and key in m[1] and (threshold is None or m[3] >= threshold)
            ]
        }

    tasks = [
        {"task_id": "qa-1", "assignee": "qa@team", "state": "active"},
        {"task_id": "other-1", "assignee": "dev", "state": "assigned"},
    ]
    beads = [
        {"id": "qa-1", "status": "closed", "closed_at": start.isoformat(), "labels": ["stage:qa", "phase-p"]},
        {"id": "other-1", "status": "closed", "closed_at": start.isoformat(), "labels": ["stage:dev", "phase-other"]},
    ]
    tick = lambda rows: nag_closed_tasks(rows, beads, "lead@team", "team", clock=lambda: now[0], runner=runner)
    assert tick(tasks) == []
    assert len(mailbox) == 2
    sends = [call for call in calls if call[0] == "send"]
    assert len(sends) == 2
    assert all(call[call.index("--as") + 1] == "lead" for call in sends)
    now[0] = start + timedelta(seconds=60)
    assert tick(tasks) == [] and len(mailbox) == 2
    now[0] = start + timedelta(seconds=600)
    assert tick(tasks) == []
    assert sum(target == "lead" for target, *_ in mailbox) == 2
    sends = [call for call in calls if call[0] == "send"]
    assert len(sends) == 6
    assert all(call[call.index("--as") + 1] == "lead" for call in sends)
    now[0] += timedelta(seconds=181)
    assert tick(tasks) == []
    assert sum(target == "lead" for target, *_ in mailbox) == 2
    before = len(calls)
    assert tick([{**task, "state": "complete"} for task in tasks]) == []
    assert len(calls) == before
    assert all("--all" in call for call in calls if call[0] == "list")
    assert any("bead qa-1 is closed; close task qa-1 with atm task close" in body for _, body, *_ in mailbox)


def test_sends_set_bare_phase_lead_identity_and_team_environment(monkeypatch):
    start = datetime(2026, 1, 1, tzinfo=UTC)
    observed = []

    def command(args, fix, *, env=None, **_):
        if args[1] == "send":
            actor = args[args.index("--as") + 1]
            observed.append((args[1], actor, env["ATM_IDENTITY"], env["ATM_TEAM"]))
            assert "@" not in actor and "@" not in env["ATM_IDENTITY"]
            assert actor == env["ATM_IDENTITY"]
            assert env["ATM_TEAM"] == "team"
            return Ok(Output(0, "{}"))
        return Ok(Output(0, '{"rows": []}'))

    monkeypatch.setattr(run_command, "run_result", command)
    task = {"task_id": "qa-1", "assignee": "qa@team", "state": "active"}
    bead = {"id": "qa-1", "status": "closed", "closed_at": start.isoformat()}

    assert (
        nag_closed_tasks(
            [task],
            [bead],
            "lead@team",
            "team",
            clock=lambda: start + timedelta(seconds=600),
        )
        == []
    )
    assert observed == [("send", "lead", "lead", "team")] * 2


def test_failed_mailbox_read_does_not_send_or_block_another_task():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    tasks = [
        {"task_id": "a", "assignee": "qa", "state": "active"},
        {"task_id": "b", "assignee": "dev", "state": "assigned"},
    ]
    beads = [{"id": task["task_id"], "status": "closed", "closed_at": start.isoformat()} for task in tasks]
    calls = []

    def runner(args, **kwargs):
        calls.append(args)
        if args[0] == "list" and args[1] == "qa":
            raise RuntimeError("mailbox unavailable")
        return {"rows": []} if args[0] == "list" else {}

    skips = nag_closed_tasks(tasks, beads, "lead", "team", clock=lambda: start, runner=runner)
    assert "NAG_FAILED: a" in skips[0]["body"] and "retry" in skips[0]["body"]
    assert [call[1] for call in calls if call[0] == "send"] == ["dev"]


def test_invalid_closure_time_does_not_send():
    task = {"task_id": "a", "assignee": "qa", "state": "active"}
    bead = {"id": "a", "status": "closed", "closed_at": "invalid"}
    calls = []
    skips = nag_closed_tasks(
        [task],
        [bead],
        "lead",
        "team",
        clock=lambda: datetime(2026, 1, 1, tzinfo=UTC),
        runner=lambda args: calls.append(args),
    )
    assert calls == [] and "NAG_FAILED: a" in skips[0]["body"]


def test_missing_lead_still_reminds_holder_and_names_remedy():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    task = {"task_id": "a", "assignee": "qa", "state": "active"}
    bead = {"id": "a", "status": "closed", "closed_at": start.isoformat()}
    calls = []

    def runner(args, **kwargs):
        calls.append(args)
        return {"rows": []} if args[0] == "list" else {}

    skips = nag_closed_tasks([task], [bead], None, "team", clock=lambda: start, runner=runner)
    assert [call[0] for call in calls] == ["list", "send"]
    assert "set phase-lead in the phase file" in skips[0]["body"]
