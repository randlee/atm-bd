import json

import pytest
from atm_bd import cron_collect
from atm_bd.cron_errors import CronFailure


@pytest.fixture
def setup(monkeypatch, tmp_path):
    (tmp_path / "work.j2").write_text("{{ task_id }}")
    data = {"tasks": [], "members": [{"name": "dev", "alias": "alias", "extra": {"max_tasks": 1}}]}

    def command(args, repo):
        return json.dumps(data["tasks"] if args[1] == "task" else {"members": data["members"]})

    monkeypatch.setattr(cron_collect, "_command", command)
    envelope = {"team": "team", "caller": {"identity": "lead"}}

    def run(beads, extra=None):
        return cron_collect.assign_actions(envelope, beads, tmp_path, "test.cron", extra)

    return data, run


def bead(ident="one", assignee="dev", template="work.j2", priority=1):
    return {"id": ident, "assignee": assignee, "priority": priority, "metadata": {"template": template, "repo": "r"}}


def test_assign(setup):
    _, run = setup
    actions, skips = run([bead()])
    request = actions[0]["request"]
    assert not skips and actions[0]["command"] == "task.assign" and actions[0]["as"] == "lead"
    assert request["to"] == {"agent": "dev", "team": "team"}
    assert request["requires_ack"] is False and request["nudge_mode"] == "deferred"
    assert request["message_source"]["Template"]["explicit_values"] == {
        "template": "work.j2",
        "repo": "r",
        "task_id": "one",
        "assigned_by": "test.cron",
    }


@pytest.mark.parametrize("template", [None, "../outside"])
def test_no_usable_template(setup, template):
    _, run = setup
    assert run([bead(template=template)]) == ([], [])


def test_off_roster(setup):
    _, run = setup
    actions, skips = run([bead(assignee="stranger")])
    assert not actions and "stranger" in skips[0]["body"] and "roster" in skips[0]["body"]


def test_busy(setup):
    data, run = setup
    data["tasks"] = [{"task_id": "one", "assignee": "dev", "state": "active"}]
    assert run([bead()]) == ([], [])


def test_capacity_and_tick_dedup(setup):
    _, run = setup
    actions, skips = run([bead("c", priority=3), bead("a"), bead("b", priority=2)])
    assert [action["request"]["task_id"] for action in actions] == ["a", "b"] and not skips


@pytest.mark.parametrize("extra", [{"max_tasks": 0}, {"max_tasks": True}, {"max_tasks": "2"}, {}])
def test_malformed_max_tasks_defaults_to_one(setup, extra):
    data, run = setup
    data["members"][0]["extra"] = extra
    actions, skips = run([bead("a"), bead("b"), bead("c")])
    assert [action["request"]["task_id"] for action in actions] == ["a", "b"]
    assert not skips


def test_alias_counted(setup):
    data, run = setup
    data["tasks"] = [{"task_id": "old", "assignee": "alias", "state": "assigned"}]
    actions, _ = run([bead("a"), bead("b", assignee="alias")])
    assert [action["request"]["task_id"] for action in actions] == ["a"]


def test_extra_values(setup):
    _, run = setup
    actions, _ = run([bead()], lambda row: {"provider": row["id"], "repo": "override"})
    values = actions[0]["request"]["message_source"]["Template"]["explicit_values"]
    assert values["provider"] == "one" and values["repo"] == "override"


@pytest.mark.parametrize("failed", ["task", "members"])
def test_read_failure(monkeypatch, setup, failed):
    _, run = setup

    def command(args, repo):
        if args[1] == failed:
            raise OSError("controlled failure")
        return "[]"

    monkeypatch.setattr(cron_collect, "_command", command)
    with pytest.raises(CronFailure) as caught:
        run([bead()])
    message = caught.value.message()
    expected = "atm task list --all --team team --json" if failed == "task" else "atm members --team team --json"
    assert expected in message and "Run `" in message and "check atm is on PATH" in message
