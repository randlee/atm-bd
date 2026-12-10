from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd_types import Status

from .hook_support import load

cron = load("atm-bd-cron-impl.py")


def bead(
    ident,
    *,
    assignee=None,
    parent=None,
    status=Status.OPEN,
    blocked=(),
    priority=1,
    metadata=None,
):
    return SimpleNamespace(
        id=ident,
        assignee=assignee,
        parent_id=parent,
        status=status,
        open_blockers=blocked,
        priority=priority,
        template="templates/work.xml.j2",
        metadata=metadata or {},
    )


class FakeCache:
    def __init__(self, rows):
        self.rows, self.closed = rows, False

    def list(self):
        return self.rows

    def close_handle(self):
        self.closed = True


def envelope():
    return {"phase": "p1", "team": "team", "caller": {"identity": "lead"}}


def setup_template(tmp_path, monkeypatch):
    directory = tmp_path / "templates"
    directory.mkdir()
    (directory / "work.xml.j2").write_text("{{ task_id }}")
    monkeypatch.setattr(cron, "ROOT", tmp_path)


def test_dispatch_uses_metadata_respects_alias_capacity_and_deduplicates(
    tmp_path, monkeypatch
):
    setup_template(tmp_path, monkeypatch)
    rows = [
        bead("a", assignee="dev", metadata={"repo": "org/repo", "pr_number": 7}),
        bead("b", assignee="dev-alias"),
        bead("c", assignee="dev"),
        bead("d", assignee="qa"),
    ]
    cache = FakeCache(rows)

    def read(*args):
        if args[:3] == ("atm", "task", "list"):
            return [{"task_id": "old", "assignee": "dev-alias", "state": "active"}]
        if args[:2] == ("atm", "members"):
            return {
                "members": [
                    {"name": "dev", "alias": "dev-alias", "extra": {"max_tasks": 1}},
                    {"name": "qa", "extra": {"max_tasks": "invalid"}},
                ]
            }
        raise AssertionError(args)

    result = cron.run(envelope(), lambda _: cache, read)
    actions = result["atm-action"]
    assert [a["request"]["task_id"] for a in actions] == ["a", "d"]
    values = actions[0]["request"]["message_source"]["Template"]["explicit_values"]
    assert (
        values["repo"] == "org/repo"
        and values["pr_number"] == 7
        and values["task_id"] == "a"
    )
    assert actions[0]["request"]["to"] == {"agent": "dev", "team": "team"}
    assert cache.closed


def test_dispatch_closes_nested_parents_after_reread(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    rows = [
        bead("root"),
        bead("group", parent="root"),
        bead("child", parent="group", status=Status.CLOSED),
    ]
    cache = FakeCache(rows)
    closed = {"child"}
    operations = []

    def read(*args):
        operations.append(args)
        if args[:3] == ("atm", "task", "list"):
            return []
        if args[:2] == ("atm", "members"):
            return {"members": []}
        if args[:2] == ("bd", "show"):
            return [{"id": args[2], "status": "open", "assignee": None}]
        if args[:2] == ("bd", "list"):
            return [
                {"id": b.id, "status": "closed" if b.id in closed else "open"}
                for b in rows
                if b.parent_id == args[3]
            ]
        if args[:2] == ("bd", "close"):
            closed.add(args[2])
            return {}
        raise AssertionError(args)

    assert cron.run(envelope(), lambda _: cache, read) == {"result": "pass-through"}
    assert [args[2] for args in operations if args[:2] == ("bd", "close")] == [
        "group",
        "root",
    ]
    assert cache.closed


def test_parent_recheck_prevents_close_if_child_reopened(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    cache = FakeCache(
        [bead("parent"), bead("child", parent="parent", status=Status.CLOSED)]
    )
    calls = []

    def read(*args):
        calls.append(args)
        if args[:3] == ("atm", "task", "list"):
            return []
        if args[:2] == ("atm", "members"):
            return {"members": []}
        if args[:2] == ("bd", "show"):
            return [{"status": "open", "assignee": None}]
        if args[:2] == ("bd", "list"):
            return [{"id": "child", "status": "open"}]
        raise AssertionError(args)

    assert cron.run(envelope(), lambda _: cache, read) == {"result": "pass-through"}
    assert not any(args[:2] == ("bd", "close") for args in calls)


def test_phase_end_graph_has_parallel_reviews_and_gated_completion():
    import subprocess
    import tomllib

    path = Path(__file__).resolve().parents[1] / "formulas/phase-end.formula.toml.j2"
    result = subprocess.run(
        [
            "sc-compose",
            "render",
            "--root",
            str(path.parents[1]),
            "--file",
            "formulas/phase-end.formula.toml.j2",
            "--var-file",
            str(path.parents[1] / "tests/phase-end-examples.json"),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    steps = {s["id"]: s for s in tomllib.loads(result.stdout)["steps"]}
    assert set(steps) == {
        "land_stack",
        "create_pr",
        "phase_review",
        "findings_audit",
        "fixes",
        "complete_pr",
    }
    assert (
        steps["phase_review"]["needs"]
        == steps["findings_audit"]["needs"]
        == ["create_pr"]
    )
    assert steps["fixes"]["needs"] == ["phase_review", "findings_audit"]
    assert steps["complete_pr"]["needs"] == ["fixes"]


def test_open_fix_qa_keeps_fixes_parent_open(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    rows = [
        bead("fixes"),
        bead("group", parent="fixes"),
        bead("fix", parent="group", status=Status.CLOSED),
        bead("qa", parent="group", assignee="qa", status=Status.OPEN),
    ]
    cache = FakeCache(rows)
    calls = []

    def read(*args):
        calls.append(args)
        if args[:3] == ("atm", "task", "list"):
            return [{"task_id": "qa", "assignee": "qa", "state": "active"}]
        if args[:2] == ("atm", "members"):
            return {"members": []}
        raise AssertionError(args)

    assert cron.run(envelope(), lambda _: cache, read) == {"result": "pass-through"}
    assert not any(args[:2] == ("bd", "close") for args in calls)


def test_malformed_roster_extra_defaults_to_two_slots(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    cache = FakeCache(
        [bead("a", assignee="qa"), bead("b", assignee="qa"), bead("c", assignee="qa")]
    )

    def read(*args):
        if args[:3] == ("atm", "task", "list"):
            return []
        if args[:2] == ("atm", "members"):
            return {"members": [{"name": "qa", "extra": None}]}
        raise AssertionError(args)

    result = cron.run(envelope(), lambda _: cache, read)
    assert [a["request"]["task_id"] for a in result["atm-action"]] == ["a", "b"]


def test_dev_assignment_receives_phase_provider_create(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    (tmp_path / "templates/dev.xml.j2").write_text("{{ provider.create }}")
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd/phase-p1.toml").write_text("""[provider]
head = ["provider", "head"]
checks = ["provider", "checks"]
failing = ["failed"]
pending = ["pending"]
passing = ["passed"]
create = "provider pr create"
""")
    monkeypatch.chdir(tmp_path)
    row = bead("dev", assignee="dev")
    row.template = "templates/dev.xml.j2"
    cache = FakeCache([row])

    def read(*args):
        if args[:3] == ("atm", "task", "list"):
            return []
        if args[:2] == ("atm", "members"):
            return {"members": []}
        raise AssertionError(args)

    result = cron.run(envelope(), lambda _: cache, read)
    values = result["atm-action"][0]["request"]["message_source"]["Template"][
        "explicit_values"
    ]
    assert values["provider"] == {"create": "provider pr create"}


def test_invalid_phase_provider_returns_a_typed_refusal(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    (tmp_path / "templates/dev.xml.j2").write_text("{{ provider.create }}")
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd/phase-p1.toml").write_text(
        '[provider]\ncreate = "only-create"\n'
    )
    monkeypatch.chdir(tmp_path)
    row = bead("dev", assignee="dev")
    row.template = "templates/dev.xml.j2"

    def read(*args):
        if args[:3] == ("atm", "task", "list"):
            return []
        if args[:2] == ("atm", "members"):
            return {"members": []}
        raise AssertionError(args)

    result = cron.run(envelope(), lambda _: FakeCache([row]), read)
    assert result["result"] == "pass-through"
    assert "PHASE_CONFIG_INVALID" in result["cron-output"][0]["body"]


@pytest.mark.parametrize("failure", ["show", "close"])
def test_failed_parent_does_not_block_ready_assignment(tmp_path, monkeypatch, failure):
    setup_template(tmp_path, monkeypatch)
    cache = FakeCache(
        [
            bead("bad"),
            bead("child", parent="bad", status=Status.CLOSED),
            bead("ready", assignee="qa"),
        ]
    )

    def read(*args):
        if args[:3] == ("atm", "task", "list"):
            return []
        if args[:2] == ("atm", "members"):
            return {"members": []}
        if args[:2] == ("bd", failure):
            raise RuntimeError("controlled failure")
        if args[:2] == ("bd", "show"):
            return [{"status": "open", "assignee": None}]
        if args[:2] == ("bd", "list"):
            return [{"id": "child", "status": "closed"}]
        raise AssertionError(args)

    result = cron.run(envelope(), lambda _: cache, read)
    assert [a["request"]["task_id"] for a in result["atm-action"]] == ["ready"]
    assert "skipped bad: controlled failure" in result["cron-output"][0]["body"]
    assert cache.closed


def test_failed_assignment_does_not_block_next_bead(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    (tmp_path / "templates/dev.xml.j2").write_text("{{ provider.create }}")
    broken = bead("broken", assignee="dev")
    broken.template = "templates/dev.xml.j2"
    cache = FakeCache([broken, bead("good", assignee="qa")])

    def fail_provider(*args):
        raise RuntimeError("controlled provider failure")

    monkeypatch.setattr(cron, "provider", fail_provider)

    def read(*args):
        if args[:3] == ("atm", "task", "list"):
            return []
        if args[:2] == ("atm", "members"):
            return {"members": []}
        raise AssertionError(args)

    result = cron.run(envelope(), lambda _: cache, read)
    assert [a["request"]["task_id"] for a in result["atm-action"]] == ["good"]
    assert (
        "skipped broken: controlled provider failure"
        in result["cron-output"][0]["body"]
    )
    assert cache.closed
