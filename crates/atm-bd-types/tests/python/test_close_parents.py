import json

import pytest
from atm_bd import cron_collect
from atm_bd.cron_errors import CronFailure


def parent(ident, **values):
    return {"id": ident, "issue_type": "molecule", "assignee": "", "status": "open", **values}


def run_close(monkeypatch, tmp_path, rows):
    (tmp_path / "profile.toml").write_text('close_types = ["molecule", "task"]\n')
    calls = []

    def command(args, repo):
        calls.append(args)
        if args[1] == "list":
            return json.dumps(rows)
        return "{}"

    monkeypatch.setattr(cron_collect, "_command", command)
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
    assert calls[0] == ["bd", "list", "-l", "phase-p1", "--exclude-label", "anchor", "--all", "-n", "0", "--json"]
    assert [call[2] for call in calls[1:]] == expected


def test_nested_parents_close_bottom_up(monkeypatch, tmp_path):
    rows = [parent("a"), parent("b", parent="a"), parent("c", parent="b", status="closed")]
    result, calls = run_close(monkeypatch, tmp_path, rows)
    assert result == ["b", "a"]
    assert calls[1:] == [["bd", "close", name, "--reason", "children closed", "--json"] for name in result]


@pytest.mark.parametrize("failure", ["list", "close"])
def test_bd_failure_raises_with_command_and_fix(monkeypatch, tmp_path, failure):
    (tmp_path / "profile.toml").write_text('close_types = ["molecule"]\n')

    def command(args, repo):
        if args[1] == failure:
            raise ValueError("controlled failure")
        return json.dumps([parent("p"), parent("c", parent="p", status="closed")])

    monkeypatch.setattr(cron_collect, "_command", command)
    with pytest.raises(CronFailure) as caught:
        cron_collect.close_parents("p1", tmp_path)
    message = caught.value.message()
    assert (
        "bd list -l phase-p1 --exclude-label anchor --all -n 0 --json"
        if failure == "list"
        else "bd close p --reason 'children closed' --json"
    ) in message
    assert "Run `bd " in message and "check bd is on PATH and the phase beads db opens" in message
