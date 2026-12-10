"""Task collection remains available for the queue viewer."""

import json
from types import SimpleNamespace

from atm_bd import cron_collect


def test_every_team_task_counts_with_or_without_a_bead_and_an_unknown_state_is_not_open(monkeypatch, tmp_path):
    from atm_bd_types import TaskFact, TaskState

    rows = [
        {"task_id": "b1", "assignee": "dev", "state": "active", "team": "team"},
        {"task_id": "side-job", "assignee": "dev", "state": "assigned", "team": "team"},
        {"task_id": "old", "assignee": "dev", "state": "cancelled", "team": "team"},
        {"task_id": "b2", "assignee": "dev", "state": "active", "team": "other-team"},
    ]
    monkeypatch.setattr(cron_collect, "_command", lambda *_: json.dumps(rows))
    beads = [SimpleNamespace(id="b1"), SimpleNamespace(id="b2")]
    assert cron_collect.collect_tasks(tmp_path, beads, "team") == [
        TaskFact("b1", "dev", TaskState.ACTIVE, "b1"),
        TaskFact("side-job", "dev", TaskState.ASSIGNED, None),
        TaskFact("old", "dev", TaskState.COMPLETE, None),
    ]
