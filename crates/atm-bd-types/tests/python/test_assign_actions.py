import json

import pytest
from atm_bd import cron_collect
from atm_bd.cron_errors import CronFailure


@pytest.fixture
def setup(monkeypatch, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    (tmp_path / "work.j2").write_text("{{ task_id }}")
    data = {
        "tasks": [],
        "members": [{"name": "dev", "alias": "alias", "extra": {"max_tasks": 1}}],
        "timeouts": [],
        "beads": [],
    }

    def command(args, repo, *, timeout=None):
        data["timeouts"].append(timeout)
        return json.dumps(data["tasks"] if args[1] == "task" else {"members": data["members"]})

    monkeypatch.setattr(cron_collect, "_command", command)
    monkeypatch.setattr(cron_collect, "_check_template", lambda *_: None)
    monkeypatch.setattr(cron_collect.Bd, "ids", lambda self, ids: [b for b in data["beads"] if b["id"] in ids])
    envelope = {"team": "team", "caller": {"identity": "lead"}}

    def run(beads, deadline=None):
        return cron_collect.assign_actions(envelope, beads, tmp_path, "test.cron", deadline=deadline)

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
def test_assigned_bead_without_valid_template_is_reported(setup, template):
    _, run = setup
    actions, skips = run([bead(template=template)])
    assert not actions and skips[0]["body"].startswith("skipped one:")
    assert "no template" in skips[0]["body"] if template is None else "outside template_root" in skips[0]["body"]


def test_assigned_bead_without_template_metadata_is_reported(setup):
    _, run = setup
    missing = bead()
    del missing["metadata"]["template"]
    actions, skips = run([missing])
    assert not actions and skips[0]["body"] == "skipped one: no template"


def test_assigned_bead_with_missing_template_is_reported(setup):
    _, run = setup
    actions, skips = run([bead(template="missing.xml")])
    assert not actions and skips[0]["body"] == "skipped one: template not found: missing.xml"


def test_unassigned_bead_reports_assignment_remedy(setup):
    _, run = setup
    actions, skips = run([bead(assignee=None, template=None)])
    assert not actions and len(skips) == 1
    assert "skip one" in skips[0]["body"]
    assert "bd update one --assignee <lead>" in skips[0]["body"]


def test_unassigned_ready_finding_is_reported_with_stubs(monkeypatch, tmp_path):
    monkeypatch.setattr(cron_collect, "_atm", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(cron_collect, "_roster", lambda *_args, **_kwargs: [])
    actions, skips = cron_collect.assign_actions(
        {"team": "team", "caller": {"identity": "lead"}},
        [{"id": "finding-1", "assignee": None, "priority": 1, "metadata": {}}],
        tmp_path,
        "test.cron",
        tasks=[],
    )
    assert actions == []
    assert len(skips) == 1
    assert "finding-1" in skips[0]["body"]
    assert "bd update finding-1 --assignee <lead>" in skips[0]["body"]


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
    assert [action["request"]["task_id"] for action in actions] == ["a", "b"]
    assert "CAPACITY_EXCEEDED" in skips[0]["body"]


@pytest.mark.parametrize("extra", [{"max_tasks": 0}, {"max_tasks": True}, {"max_tasks": "2"}, {}])
def test_malformed_max_tasks_defaults_to_one(setup, extra):
    data, run = setup
    data["members"][0]["extra"] = extra
    actions, skips = run([bead("a"), bead("b"), bead("c")])
    assert [action["request"]["task_id"] for action in actions] == ["a", "b"]
    assert "CAPACITY_EXCEEDED" in skips[0]["body"]


def test_alias_counted(setup):
    data, run = setup
    data["tasks"] = [{"task_id": "old", "assignee": "alias", "state": "assigned"}]
    actions, _ = run([bead("a"), bead("b", assignee="alias")])
    assert [action["request"]["task_id"] for action in actions] == ["a"]


@pytest.mark.parametrize("failed", ["task", "members"])
def test_read_failure(monkeypatch, setup, failed):
    _, run = setup

    def command(args, repo, *, timeout=None):
        if args[1] == failed:
            raise OSError("controlled failure")
        return "[]"

    monkeypatch.setattr(cron_collect, "_command", command)
    with pytest.raises(CronFailure) as caught:
        run([bead()])
    message = caught.value.message()
    expected = "atm task list --all --team team --json" if failed == "task" else "atm members --team team --json"
    assert expected in message and "Run `" in message and "check atm is on PATH" in message


def test_each_atm_call_gets_remaining_deadline(setup, monkeypatch):
    data, run = setup
    ticks = iter([10.0, 12.0])
    monkeypatch.setattr(cron_collect.time, "monotonic", lambda: next(ticks))
    actions, skips = run([bead()], deadline=15.0)
    assert actions and not skips
    assert data["timeouts"] == [5.0, 3.0]


def test_expired_deadline_names_the_atm_command(setup, monkeypatch):
    data, run = setup
    ticks = iter([10.0, 16.0])
    monkeypatch.setattr(cron_collect.time, "monotonic", lambda: next(ticks))
    with pytest.raises(CronFailure) as caught:
        run([bead()], deadline=15.0)
    assert data["timeouts"] == [5.0]
    assert "atm members --team team --json" in caught.value.message()


def test_extra_values_reach_the_rendered_assignment(setup, tmp_path, monkeypatch):
    import os
    import shutil
    import subprocess

    executable = os.environ.get("ATM_TEST_ATM") or shutil.which("atm")
    if not executable:
        pytest.skip("ATM_TEST_ATM or atm on PATH is required")
    (tmp_path / "work.j2").write_text(
        "---\nname: test\nformat: markdown\nrequired_variables: [task_id, worktree]\n---\n"
        "Task {{ task_id }} uses {{ worktree }}\n"
    )
    monkeypatch.setattr(cron_collect.time, "monotonic", lambda: 10.0)
    item = bead()
    item["metadata"]["worktree"] = "old"
    actions, skips = cron_collect.assign_actions(
        {"team": "team", "caller": {"identity": "lead"}},
        [item],
        tmp_path,
        "test.cron",
        lambda row: {"worktree": f"/work/{row['id']}"},
        deadline=30.0,
    )
    assert not skips and len(actions) == 1
    values = actions[0]["request"]["message_source"]["Template"]["explicit_values"]
    assert values["worktree"] == "/work/one"
    variables = tmp_path / "vars.json"
    variables.write_text(json.dumps(values))
    result = subprocess.run(
        [executable, "compose", "--template", str(tmp_path / "work.j2"), "--vars", str(variables)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Task one uses /work/one" in result.stdout


def test_capacity_skip_keeps_a_remedy(setup):
    data, run = setup
    data["tasks"] = [
        {"task_id": "done", "assignee": "dev", "state": "active"},
        {"task_id": "busy", "assignee": "dev", "state": "assigned"},
    ]
    actions, skips = run([bead("next")])
    assert not actions
    assert all(part in skips[0]["body"] for part in ("CAPACITY_EXCEEDED", "next", "dev", "2/2", "Finish an open task"))


def test_lite_queue_warnings_use_dispatch_skips(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from atm_bd_lite import PhaseProfile

    monkeypatch.setattr("atm_bd_lite.Bd.ready", lambda self, phase: [{"id": "queued"}])
    monkeypatch.setattr(
        "atm_bd_lite.assign_actions",
        lambda *args: ([], [{"body": "CAPACITY_EXCEEDED: queued dev 2/2; Close stale ATM tasks"}]),
    )
    ctx = SimpleNamespace(
        config=SimpleNamespace(phase="p"), beads_repo=tmp_path, team="team", identity="lead", profile="atm-bd-lite"
    )
    assert "CAPACITY_EXCEEDED" in PhaseProfile().queue_warnings(ctx)[0]


def test_missing_required_vars_skip_bad_bead_and_keep_good(setup, monkeypatch):
    _, run = setup

    def check(raw, values):
        if values["task_id"] == "bad":
            raise ValueError(
                "TEMPLATE_RENDER_FAILED missing repo; written by create_pr. Remedy: bd update bad --metadata ..."
            )

    monkeypatch.setattr(cron_collect, "_check_template", check)
    actions, skips = run([bead("bad", priority=1), bead("good", priority=2)])
    assert [action["request"]["task_id"] for action in actions] == ["good"]
    assert all(part in skips[0]["body"] for part in ("bad", "TEMPLATE_RENDER_FAILED", "repo", "create_pr", "bd update"))


def test_frontmatter_reports_missing_metadata_in_one_line():
    raw = b"---\nname: qa\nrequired_variables: [task_id, repo, commit]\n---\nhello"
    with pytest.raises(ValueError) as caught:
        cron_collect._check_template(raw, {"task_id": "dog-qa"})
    message = str(caught.value)
    assert all(
        part in message
        for part in (
            "TEMPLATE_RENDER_FAILED",
            "commit, repo",
            "create_pr",
            "land-assignment",
            "bd update dog-qa --metadata",
        )
    )
    assert "\n" not in message


def test_required_nested_variables_accept_nested_values():
    raw = b"---\nname: nested\nrequired_variables: [meta.repo]\n---\nhello"
    cron_collect._check_template(raw, {"task_id": "dog-qa", "meta": {"repo": "owner/repo"}})
    cron_collect._check_template(raw, {"task_id": "dog-qa", "meta": {}})
