from __future__ import annotations

from pathlib import Path

import pytest

from .hook_support import load

cron = load("atm-bd-cron-impl.py")


def envelope():
    return {"phase": "p1", "team": "team", "caller": {"identity": "lead"}}


def bead(
    ident, *, assignee=None, parent=None, status="open", priority=1, metadata=None
):
    return {
        "id": ident,
        "assignee": assignee,
        "parent": parent,
        "status": status,
        "issue_type": "molecule",
        "priority": priority,
        "metadata": {"template": "templates/work.xml.j2", **(metadata or {})},
    }


def setup_template(tmp_path, monkeypatch):
    directory = tmp_path / "templates"
    directory.mkdir()
    (directory / "work.xml.j2").write_text("{{ task_id }}")
    (tmp_path / "profile.toml").write_text('close_types = ["molecule", "task"]\n')
    monkeypatch.setattr(cron, "ROOT", tmp_path)


def reader(*, rows=(), ready=(), tasks=(), members=()):
    def read(*args):
        if args[:2] == ("bd", "list"):
            if "--parent" in args:
                parent = args[args.index("--parent") + 1]
                return [row for row in rows if row.get("parent") == parent]
            return list(rows)
        if args[:2] == ("bd", "ready"):
            return list(ready)
        if args[:3] == ("atm", "task", "list"):
            return list(tasks)
        if args[:2] == ("atm", "members"):
            return {"members": list(members)}
        raise AssertionError(args)

    return read


def test_dispatch_preserves_capacity_aliases_metadata_and_dedup(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    rows = [
        bead("a", assignee="dev", metadata={"repo": "org/repo", "pr_number": 7}),
        bead("b", assignee="dev-alias"),
        bead("c", assignee="dev"),
        bead("d", assignee="qa"),
    ]
    read = reader(
        rows=rows,
        ready=rows,
        tasks=[{"task_id": "old", "assignee": "dev-alias", "state": "active"}],
        members=[
            {"name": "dev", "alias": "dev-alias", "extra": {"max_tasks": 1}},
            {"name": "qa", "extra": {"max_tasks": "invalid"}},
        ],
    )
    result = cron.run(envelope(), read)
    assert [a["request"]["task_id"] for a in result["atm-action"]] == ["a", "d"]
    request = result["atm-action"][0]["request"]
    assert request["to"] == {"agent": "dev", "team": "team"}
    assert (
        request["message_source"]["Template"]["explicit_values"]["repo"] == "org/repo"
    )


def test_ready_and_parent_queries_are_exactly_phase_scoped(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    rows = [
        bead("in", assignee="dev"),
        bead("other", assignee="dev"),
        bead("unlabelled", assignee="dev"),
        bead("anchor", assignee="dev"),
        bead("unassigned"),
    ]
    labels = {
        "in": ["phase-p1"],
        "other": ["phase-p2"],
        "unlabelled": [],
        "anchor": ["phase-p1", "anchor"],
        "unassigned": ["phase-p1"],
    }
    seen = []

    def read(*args):
        seen.append(args)
        if args[0] == "bd":
            assert args[:2] in (("bd", "list"), ("bd", "ready"))
            assert args[2:6] == ("-l", "phase-p1", "--exclude-label", "anchor")
            return [
                row
                for row in rows
                if "phase-p1" in labels[row["id"]] and "anchor" not in labels[row["id"]]
            ]
        return reader()(*args)

    result = cron.run(envelope(), read)
    assert [a["request"]["task_id"] for a in result["atm-action"]] == ["in"]
    assert (
        "bd",
        "ready",
        "-l",
        "phase-p1",
        "--exclude-label",
        "anchor",
        "-n",
        "0",
        "--json",
    ) in seen


def test_parent_recheck_and_nested_close(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    rows = [
        bead("root"),
        bead("group", parent="root"),
        bead("child", parent="group", status="closed"),
    ]
    closed = {"child"}
    operations = []

    def read(*args):
        operations.append(args)
        if args[:2] == ("bd", "list"):
            if "--parent" in args:
                parent = args[args.index("--parent") + 1]
                return [
                    {**row, "status": "closed" if row["id"] in closed else "open"}
                    for row in rows
                    if row.get("parent") == parent
                ]
            return rows
        if args[:2] == ("bd", "ready"):
            return [
                row
                for row in rows
                if row["id"] == "group" or (row["id"] == "root" and "group" in closed)
            ]
        if args[:2] == ("bd", "close"):
            closed.add(args[2])
            return {}
        return reader()(*args)

    assert cron.run(envelope(), read) == {"result": "pass-through"}
    assert [args[2] for args in operations if args[:2] == ("bd", "close")] == [
        "group",
        "root",
    ]


def test_parent_not_reported_ready_is_not_closed(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    rows = [bead("parent"), bead("child", parent="parent", status="closed")]
    calls = []

    def read(*args):
        calls.append(args)
        return reader(rows=rows, ready=[])(*args)

    assert cron.run(envelope(), read) == {"result": "pass-through"}
    assert not any(args[:2] == ("bd", "close") for args in calls)


def test_parent_of_unlisted_type_is_not_closed(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    parent = {**bead("parent"), "issue_type": "epic"}
    rows = [parent, bead("child", parent="parent", status="closed")]
    calls = []

    def read(*args):
        calls.append(args)
        return reader(rows=rows, ready=[parent])(*args)

    assert cron.run(envelope(), read) == {"result": "pass-through"}
    assert not any(args[:2] == ("bd", "close") for args in calls)


def test_reopened_child_prevents_parent_close(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    rows = [bead("parent"), bead("child", parent="parent", status="closed")]
    operations = []

    def read(*args):
        operations.append(args)
        if args[:2] == ("bd", "list") and "--parent" in args:
            return [bead("child", parent="parent", status="open")]
        return reader(rows=rows, ready=[rows[0]])(*args)

    assert cron.run(envelope(), read) == {"result": "pass-through"}
    assert not any(args[:2] == ("bd", "close") for args in operations)


def test_open_fix_qa_keeps_fixes_parent_open(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    rows = [
        bead("fixes"),
        bead("group", parent="fixes"),
        bead("fix", parent="group", status="closed"),
        bead("qa", parent="group", assignee="qa"),
    ]
    read = reader(
        rows=rows,
        ready=[rows[-1]],
        tasks=[{"task_id": "qa", "assignee": "qa", "state": "active"}],
    )
    assert cron.run(envelope(), read) == {"result": "pass-through"}


def test_malformed_roster_defaults_to_two_slots(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    rows = [
        bead("a", assignee="qa"),
        bead("b", assignee="qa"),
        bead("c", assignee="qa"),
    ]
    result = cron.run(
        envelope(),
        reader(rows=rows, ready=rows, members=[{"name": "qa", "extra": None}]),
    )
    assert [a["request"]["task_id"] for a in result["atm-action"]] == ["a", "b"]


def test_dev_assignment_receives_phase_provider_create(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    (tmp_path / "templates/dev.xml.j2").write_text("{{ provider.create }}")
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd/phase-p1.toml").write_text(
        '[provider]\nhead = ["provider", "head"]\nchecks = ["provider", "checks"]\nfailing = ["failed"]\npending = ["pending"]\npassing = ["passed"]\ncreate = "provider pr create"\n'
    )
    monkeypatch.chdir(tmp_path)
    row = bead("dev", assignee="dev", metadata={"template": "templates/dev.xml.j2"})
    result = cron.run(envelope(), reader(rows=[row], ready=[row]))
    values = result["atm-action"][0]["request"]["message_source"]["Template"][
        "explicit_values"
    ]
    assert values["provider"] == {"create": "provider pr create"}


def test_invalid_phase_provider_reports_error(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    (tmp_path / "templates/dev.xml.j2").write_text("{{ provider.create }}")
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd/phase-p1.toml").write_text(
        '[provider]\ncreate = "only-create"\n'
    )
    monkeypatch.chdir(tmp_path)
    row = bead("dev", assignee="dev", metadata={"template": "templates/dev.xml.j2"})
    result = cron.run(envelope(), reader(rows=[row], ready=[row]))
    assert result["result"] == "handled"
    assert "PHASE_CONFIG_INVALID" in result["cron-output"][0]["body"]


@pytest.mark.parametrize("failed", ["list", "ready"])
def test_bd_read_failure_is_refused(tmp_path, monkeypatch, failed):
    setup_template(tmp_path, monkeypatch)

    def run_command(args, **kwargs):
        if args[:2] == ("bd", failed):
            return cron.subprocess.CompletedProcess(
                args, 1, "", "controlled bd failure"
            )
        return cron.subprocess.CompletedProcess(args, 0, "[]", "")

    monkeypatch.setattr(cron.subprocess, "run", run_command)
    result = cron.run(envelope(), cron.command)
    command = f"bd {failed} -l phase-p1 --exclude-label anchor "
    command += "--all -n 0 --json" if failed == "list" else "-n 0 --json"
    assert result["result"] == "refused"
    assert f"bd command failed: {command}: controlled bd failure" in result["message"]
    assert f"Run `{command}` in the repo" in result["message"]
    assert "check bd is on PATH and the phase beads db opens" in result["message"]


@pytest.mark.parametrize("failed", ["list", "close"])
def test_parent_bd_failure_is_reported_and_other_work_continues(
    tmp_path, monkeypatch, failed
):
    setup_template(tmp_path, monkeypatch)
    rows = [
        bead("bad"),
        bead("child", parent="bad", status="closed"),
        bead("ready", assignee="qa"),
    ]

    def read(*args):
        if args[:2] == ("bd", failed) and (failed == "close" or "--parent" in args):
            raise RuntimeError("controlled bd failure")
        return reader(rows=rows, ready=[rows[0], rows[-1]])(*args)

    result = cron.run(envelope(), read)
    assert [a["request"]["task_id"] for a in result["atm-action"]] == ["ready"]
    assert "skipped bad: controlled bd failure" in result["cron-output"][0]["body"]


def test_parent_bd_failure_without_assignments_is_not_pass_through(
    tmp_path, monkeypatch
):
    setup_template(tmp_path, monkeypatch)
    rows = [bead("bad"), bead("child", parent="bad", status="closed")]

    def read(*args):
        if args[:2] == ("bd", "close"):
            raise RuntimeError("controlled close failure")
        return reader(rows=rows, ready=[rows[0]])(*args)

    result = cron.run(envelope(), read)
    assert result["result"] == "handled"
    assert "controlled close failure" in result["cron-output"][0]["body"]


def test_failed_assignment_does_not_block_next_bead(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    (tmp_path / "templates/dev.xml.j2").write_text("{{ provider.create }}")
    broken = bead(
        "broken", assignee="dev", metadata={"template": "templates/dev.xml.j2"}
    )
    good = bead("good", assignee="qa")

    def fail_provider(*args):
        raise RuntimeError("controlled provider failure")

    monkeypatch.setattr(cron, "provider", fail_provider)
    result = cron.run(envelope(), reader(rows=[broken, good], ready=[broken, good]))
    assert [a["request"]["task_id"] for a in result["atm-action"]] == ["good"]
    assert (
        "skipped broken: controlled provider failure"
        in result["cron-output"][0]["body"]
    )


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


def test_real_bd_ready_scope_and_failure(tmp_path, monkeypatch):
    import json
    import os
    import subprocess

    executable = os.environ.get("ATM_TEST_BD")
    if not executable:
        pytest.skip("ATM_TEST_BD is required for the real-bd integration test")
    setup_template(tmp_path, monkeypatch)
    home = tmp_path / "home"
    home.mkdir()
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("BEADS_", "DOLT_", "BD_"))
    }
    env.update(HOME=str(home), ATM_HOME=str(home), BEADS_ACTOR="test")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, env=env, check=True)
    subprocess.run(
        ["git", "config", "user.name", "Test"], cwd=tmp_path, env=env, check=True
    )
    subprocess.run(
        ["git", "config", "user.email", "test@example.test"],
        cwd=tmp_path,
        env=env,
        check=True,
    )

    def bd(*args):
        result = subprocess.run(
            [executable, *args],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
        return (
            json.loads(result.stdout)
            if args[0] != "init" and result.stdout.strip()
            else None
        )

    bd("init", "--non-interactive", "--prefix", "test", "--json")
    for name, labels in (
        ("in", "phase-p1"),
        ("other", "phase-p2"),
        ("anchor", "phase-p1,anchor"),
        ("unlabelled", ""),
    ):
        args = [
            "create",
            "--id",
            f"test-{name}",
            "--title",
            name,
            "--assignee",
            "dev",
            "--metadata",
            '{"template":"templates/work.xml.j2"}',
            "--json",
        ]
        if labels:
            args += ["-l", labels]
        bd(*args)
    all_ready = {row["id"] for row in bd("ready", "-n", "0", "--json")}
    assert all_ready == {"test-in", "test-other", "test-anchor", "test-unlabelled"}

    def read(*args):
        if args[:3] == ("atm", "task", "list"):
            return []
        if args[:2] == ("atm", "members"):
            return {"members": [{"name": "dev", "extra": {"max_tasks": 1}}]}
        return bd(*args[1:])

    result = cron.run(envelope(), read)
    assert [a["request"]["task_id"] for a in result["atm-action"]] == ["test-in"]
    assert result["atm-action"][0]["command"] == "task.assign"
    assert result["atm-action"][0]["request"]["message_source"]["Template"][
        "canonical_template_path"
    ].endswith("/templates/work.xml.j2")

    def fail_ready(*args):
        if args[:2] == ("bd", "ready"):
            return bd("ready", "--definitely-invalid")
        return read(*args)

    result = cron.run(envelope(), fail_ready)
    assert result["result"] == "refused" and "bd" in result["message"]
