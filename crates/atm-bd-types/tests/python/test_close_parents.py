import json
import subprocess

import pytest
from atm_bd import cron_collect
from atm_bd.cron_errors import CronFailure


def stub_bd(monkeypatch, command):
    real_bd = cron_collect.Bd

    def create(cwd, *, deadline=None):
        def run(args, **kwargs):
            output = command(args, cwd, timeout=kwargs["timeout"])
            return subprocess.CompletedProcess(args, 0, output, "")

        return real_bd(cwd, deadline=deadline, runner=run)

    monkeypatch.setattr(cron_collect, "Bd", create)


def parent(ident, **values):
    return {"id": ident, "issue_type": "molecule", "assignee": "", "status": "open", **values}


def run_close(monkeypatch, tmp_path, rows):
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    (tmp_path / "profile.toml").write_text('close_types = ["molecule", "task"]\n')
    calls = []

    def command(args, repo, *, timeout=None):
        calls.append(args)
        if "list" in args[:3]:
            return json.dumps(rows)
        if args[1] == "show":
            return json.dumps([{"id": name, "status": "open"} for name in args[2:-1]])
        return "{}"

    stub_bd(monkeypatch, command)
    return cron_collect.close_parents("p1", tmp_path), calls


@pytest.mark.parametrize(
    ("changes", "child_status", "expected"),
    [
        ({}, "closed", ["parent"]),
        ({"issue_type": "epic"}, "closed", []),
        ({"assignee": "dev"}, "closed", []),
        ({}, "open", []),
    ],
    ids=["listed", "unlisted", "assigned", "open-child"],
)
def test_parent_eligibility(monkeypatch, tmp_path, changes, child_status, expected):
    rows = [parent("parent", **changes), parent("child", parent="parent", status=child_status)]
    result, calls = run_close(monkeypatch, tmp_path, rows)
    assert result == expected
    assert calls[0] == [
        "bd",
        "--readonly",
        "list",
        "-l",
        "phase-p1",
        "--exclude-label",
        "anchor",
        "--all",
        "-n",
        "0",
        "--json",
    ]
    assert [call[2] for call in calls[1:]] == expected


def test_nested_parents_close_bottom_up(monkeypatch, tmp_path):
    rows = [parent("a"), parent("b", parent="a"), parent("c", parent="b", status="closed")]
    result, calls = run_close(monkeypatch, tmp_path, rows)
    assert result == ["b", "a"]
    assert calls[1:] == [["bd", "close", name, "--reason", "children closed", "--json"] for name in result]


def test_parent_with_open_blocks_dependency_stays_open(monkeypatch, tmp_path):
    (tmp_path / "home").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / "profile.toml").write_text('close_types = ["molecule"]\n')
    rows = [
        parent(
            "parent",
            dependencies=[{"issue_id": "parent", "depends_on_id": "blocker", "type": "blocks"}],
        ),
        parent("child", parent="parent", status="closed"),
    ]
    ticks = iter([10.0, 12.0])
    timeouts = []

    def command(args, repo, *, timeout=None):
        timeouts.append(timeout)
        if "list" in args[:3]:
            return json.dumps(rows)
        return json.dumps([{"id": "blocker", "status": "open"}])

    monkeypatch.setattr(cron_collect.time, "monotonic", lambda: next(ticks))
    stub_bd(monkeypatch, command)
    result = cron_collect.close_parents("p1", tmp_path, deadline=15.0)
    assert result == []
    assert timeouts == [5.0, 3.0]


def test_external_blockers_are_read_in_one_command(monkeypatch, tmp_path):
    (tmp_path / "home").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / "profile.toml").write_text('close_types = ["molecule"]\n')
    rows = [
        parent(
            "parent",
            dependencies=[
                {"issue_id": "parent", "depends_on_id": blocker, "type": "blocks"}
                for blocker in ("blocker-a", "blocker-b")
            ],
        ),
        parent("child", parent="parent", status="closed"),
    ]
    result, calls = run_close(monkeypatch, tmp_path, rows)
    assert result == []
    assert [call[1] for call in calls].count("show") == 1
    assert calls[1] == ["bd", "show", "blocker-a", "blocker-b", "--json"]


def test_closable_parent_command_gets_remaining_timeout(monkeypatch, tmp_path):
    (tmp_path / "home").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / "profile.toml").write_text('close_types = ["molecule"]\n')
    rows = [parent("p"), parent("c", parent="p", status="closed")]
    ticks = iter([10.0, 12.0])
    timeouts = []

    def command(args, repo, *, timeout=None):
        timeouts.append(timeout)
        return json.dumps(rows) if "list" in args[:3] else "{}"

    monkeypatch.setattr(cron_collect.time, "monotonic", lambda: next(ticks))
    stub_bd(monkeypatch, command)
    assert cron_collect.close_parents("p1", tmp_path, deadline=15.0) == ["p"]
    assert timeouts == [5.0, 3.0]


def test_expired_deadline_names_close_command(monkeypatch, tmp_path):
    (tmp_path / "home").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / "profile.toml").write_text('close_types = ["molecule"]\n')
    rows = [parent("p"), parent("c", parent="p", status="closed")]
    ticks = iter([10.0, 14.0])
    timeouts = []

    def command(args, repo, *, timeout=None):
        timeouts.append(timeout)
        return json.dumps(rows) if "list" in args[:3] else "{}"

    monkeypatch.setattr(cron_collect.time, "monotonic", lambda: next(ticks))
    stub_bd(monkeypatch, command)
    with pytest.raises(CronFailure) as caught:
        cron_collect.close_parents("p1", tmp_path, deadline=13.0)
    assert timeouts == [3.0]
    assert "bd close p --reason 'children closed' --json" in caught.value.message()


@pytest.mark.parametrize("failure", ["list", "close"])
def test_bd_failure_raises_with_command_and_fix(monkeypatch, tmp_path, failure):
    (tmp_path / "profile.toml").write_text('close_types = ["molecule"]\n')

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))

    def command(args, repo, *, timeout=None):
        if failure in args[:3]:
            raise ValueError("controlled failure")
        return json.dumps([parent("p"), parent("c", parent="p", status="closed")])

    stub_bd(monkeypatch, command)
    with pytest.raises(CronFailure) as caught:
        cron_collect.close_parents("p1", tmp_path)
    message = caught.value.message()
    assert (
        "bd --readonly list -l phase-p1 --exclude-label anchor --all -n 0 --json"
        if failure == "list"
        else "bd close p --reason 'children closed' --json"
    ) in message
    assert "Run `bd " in message and "check bd is on PATH and the phase beads db opens" in message
