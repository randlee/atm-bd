from __future__ import annotations

import json
from pathlib import Path

import pytest
from atm_bd import cron_collect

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
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.chdir(tmp_path)
    directory = tmp_path / ".atm-bd/atm-bd-lite/templates"
    directory.mkdir(parents=True)
    (directory / "work.xml.j2").write_text("{{ task_id }}")
    (tmp_path / "profile.toml").write_text('close_types = ["molecule", "task"]\n')
    monkeypatch.setattr(cron_collect, "_check_template", lambda *_: None)
    monkeypatch.setattr(cron, "ROOT", tmp_path)
    monkeypatch.setattr(cron, "close_parents", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(
        cron_collect,
        "_command",
        lambda args, repo, *, timeout=None, env=None: json.dumps(
            [] if args[1] == "task" else {"members": [{"name": "dev"}, {"name": "qa"}]}
        ),
    )


def reader(*, rows=(), ready=(), tasks=(), members=()):
    def read(*args, timeout=None):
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

    def run_bd(args, phase, deadline):
        seen.append(args)
        assert phase == "p1"
        assert args[1:5] == ["-l", "phase-p1", "--exclude-label", "anchor"]
        return [
            row
            for row in rows
            if "phase-p1" in labels[row["id"]] and "anchor" not in labels[row["id"]]
        ]

    monkeypatch.setattr(
        cron.Bd,
        "ready",
        lambda self, phase: run_bd(
            [
                "ready",
                "-l",
                f"phase-{phase}",
                "--exclude-label",
                "anchor",
                "-n",
                "0",
                "--json",
            ],
            phase,
            self.deadline,
        ),
    )
    result = cron.run(envelope())
    assert [a["request"]["task_id"] for a in result["atm-action"]] == ["in"]
    assert [
        "ready",
        "-l",
        "phase-p1",
        "--exclude-label",
        "anchor",
        "-n",
        "0",
        "--json",
    ] in seen


def test_dev_assignment_does_not_read_phase_provider(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    (tmp_path / ".atm-bd/atm-bd-lite/templates/dev.xml.j2").write_text("{{ task_id }}")
    (tmp_path / ".atm-bd").mkdir(exist_ok=True)
    (tmp_path / ".atm-bd/phase-p1.toml").write_text(
        '[provider]\ncreate = "invalid config"\n'
    )
    monkeypatch.chdir(tmp_path)
    row = bead("dev", assignee="dev", metadata={"template": "templates/dev.xml.j2"})
    monkeypatch.setattr(cron.Bd, "ready", lambda *_args, **_kwargs: [row])
    result = cron.run(envelope())
    values = result["atm-action"][0]["request"]["message_source"]["Template"][
        "explicit_values"
    ]
    assert values["task_id"] == "dev" and "provider" not in values
    assert values["templates"] == ".atm-bd/atm-bd-lite/templates"
    source = result["atm-action"][0]["request"]["message_source"]["Template"]
    assert (
        Path(source["canonical_template_path"])
        == tmp_path / ".atm-bd/atm-bd-lite/templates/dev.xml.j2"
    )
    import sc_compose

    assert (
        sc_compose.render_template(bytes(source["raw_file_bytes"]).decode(), values)
        == "dev"
    )


def test_tick_shares_twenty_eight_second_deadline_with_every_pass(
    tmp_path, monkeypatch
):
    setup_template(tmp_path, monkeypatch)
    ticks = iter([100.0, 104.0])
    monkeypatch.setattr(cron.time, "monotonic", lambda: next(ticks))
    deadlines = []
    ready_deadlines = []

    def close(phase, root, *, deadline=None):
        deadlines.append(("close", deadline))
        return []

    def assign(
        envelope,
        beads,
        root,
        assigned_by,
        *,
        extra_values=None,
        deadline=None,
        tasks=None,
    ):
        deadlines.append(("assign", deadline))
        return [], []

    def run_bd(args, phase, deadline):
        ready_deadlines.append(deadline)
        return []

    monkeypatch.setattr(cron, "close_parents", close)
    monkeypatch.setattr(cron, "assign_actions", assign)
    monkeypatch.setattr(
        cron.Bd,
        "ready",
        lambda self, phase: run_bd(
            [
                "ready",
                "-l",
                f"phase-{phase}",
                "--exclude-label",
                "anchor",
                "-n",
                "0",
                "--json",
            ],
            phase,
            self.deadline,
        ),
    )
    result = cron.run(envelope())
    assert result == {"result": "pass-through"}
    assert deadlines == [("close", 128.0), ("assign", 128.0)]
    assert ready_deadlines == [128.0]


def test_bd_read_failure_is_refused(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)

    from atm_bd.bd import BdError

    command = "bd ready -l phase-p1 --exclude-label anchor -n 0 --json"

    def fail(*args, **kwargs):
        raise BdError(
            f"bd command failed: {command}: controlled bd failure. Run `{command}` in the repo; check bd is on PATH and the phase beads db opens."
        )

    monkeypatch.setattr(cron.Bd, "ready", fail)
    result = cron.run(envelope())
    command = "bd ready -l phase-p1 --exclude-label anchor -n 0 --json"
    assert result["result"] == "refused"
    assert f"bd command failed: {command}: controlled bd failure" in result["message"]
    assert f"Run `{command}` in the repo" in result["message"]
    assert "check bd is on PATH and the phase beads db opens" in result["message"]


def test_failed_assignment_does_not_block_next_bead(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    broken_path = tmp_path / ".atm-bd/atm-bd-lite/templates/broken.xml.j2"
    broken_path.write_text("{{ task_id }}")
    broken = bead(
        "broken", assignee="dev", metadata={"template": "templates/broken.xml.j2"}
    )
    good = bead("good", assignee="qa")
    read_bytes = Path.read_bytes

    def controlled_read(path):
        if path == broken_path:
            raise OSError("controlled template failure")
        return read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", controlled_read)
    monkeypatch.setattr(cron.Bd, "ready", lambda *_args, **_kwargs: [broken, good])
    result = cron.run(envelope())
    assert [a["request"]["task_id"] for a in result["atm-action"]] == ["good"]
    assert (
        "skipped broken: controlled template failure"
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
        "phase_report",
    }
    assert (
        steps["phase_review"]["needs"]
        == steps["findings_audit"]["needs"]
        == ["create_pr"]
    )
    assert steps["fixes"]["needs"] == ["phase_review", "findings_audit"]
    assert steps["complete_pr"]["needs"] == ["fixes"]
    assert steps["phase_report"]["needs"] == ["fixes"]
    closed = {"land_stack", "create_pr", "phase_review", "findings_audit", "fixes"}
    assert all(need in closed for need in steps["phase_report"]["needs"])
    assert "complete_pr" not in closed
    assert (
        steps["phase_report"]["metadata"]["template"] == "templates/phase-report.xml.j2"
    )
    assert steps["phase_report"]["metadata"]["root"] == "p1"


def test_real_bd_ready_scope_and_failure(tmp_path, monkeypatch):
    import json
    import os
    import subprocess

    executable = os.environ.get("ATM_TEST_BD")
    if not executable:
        pytest.skip("ATM_TEST_BD is required for the real-bd integration test")
    import tempfile

    # bd init only ever runs in this test's temp folder with BEADS_/DOLT_/BD_ settings stripped.
    assert tmp_path.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
    setup_template(tmp_path, monkeypatch)
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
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

    fail_ready = False
    commands = []

    def read(*args, timeout=None):
        if args[:3] == ("atm", "task", "list"):
            return []
        if args[:2] == ("atm", "members"):
            return {"members": [{"name": "dev", "extra": {"max_tasks": 1}}]}
        return bd(*args[1:])

    def command(args, repo, *, timeout=None, env=None):
        assert args[0] == "atm"
        return json.dumps(read(*args, timeout=timeout))

    real_bd = cron.Bd

    def create_bd(cwd, *, deadline=None):
        def runner(args, **kwargs):
            commands.append((args, cwd))
            command_args = [executable, *args[1:]]
            if fail_ready and args[:2] == ["bd", "ready"]:
                command_args = [executable, "ready", "--definitely-invalid"]
            return subprocess.run(
                command_args,
                cwd=cwd,
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=kwargs["timeout"],
            )

        return real_bd(cwd, deadline=deadline, runner=runner)

    monkeypatch.setattr(cron_collect, "_command", command)
    monkeypatch.setattr(cron, "Bd", create_bd)
    monkeypatch.chdir(tmp_path)
    result = cron.run(envelope())
    ready_args = [
        "bd",
        "ready",
        "-l",
        "phase-p1",
        "--exclude-label",
        "anchor",
        "-n",
        "0",
        "--json",
    ]
    assert any(args == ready_args and repo == tmp_path for args, repo in commands)
    assert [a["request"]["task_id"] for a in result["atm-action"]] == ["test-in"]
    assert result["atm-action"][0]["command"] == "task.assign"
    assert result["atm-action"][0]["request"]["message_source"]["Template"][
        "canonical_template_path"
    ].endswith("/templates/work.xml.j2")

    fail_ready = True
    result = cron.run(envelope())
    assert result["result"] == "refused" and "bd" in result["message"]


def test_all_skips_use_valid_pass_through_with_output(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    item = bead("broken", assignee="dev")
    monkeypatch.setattr(cron.Bd, "ready", lambda *_args, **_kwargs: [item])

    def fail(*_args):
        raise ValueError(
            "TEMPLATE_RENDER_FAILED: missing repo; fix bead metadata and retry"
        )

    monkeypatch.setattr(cron_collect, "_check_template", fail)
    result = cron.run(envelope())
    assert result["result"] == "pass-through" and "atm-action" not in result
    assert "TEMPLATE_RENDER_FAILED" in result["cron-output"][0]["body"]


def test_open_tasks_are_batched_across_phases_for_nags(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".atm-bd").mkdir(exist_ok=True)
    (tmp_path / ".atm-bd/phase-p1.toml").write_text('phase-lead = "lead"\n')
    tasks = [
        {"task_id": "qa-task", "assignee": "qa", "state": "active"},
        {
            "task_id": "other-task",
            "bead_id": "other-bead",
            "assignee": "dev",
            "state": "assigned",
        },
        {"task_id": "finished", "assignee": "dev", "state": "complete"},
    ]
    monkeypatch.setattr(cron, "_atm", lambda args, deadline: tasks)
    monkeypatch.setattr(cron.Bd, "ready", lambda self, phase: [])
    batches = []

    def ids(self, values):
        batches.append(values)
        return [
            {
                "id": "qa-task",
                "status": "closed",
                "closed_at": "2026-01-01T00:00:00Z",
                "labels": ["stage:qa", "phase-p1"],
            },
            {
                "id": "other-bead",
                "status": "closed",
                "closed_at": "2026-01-01T00:00:00Z",
                "labels": ["phase-other"],
            },
        ]

    monkeypatch.setattr(cron.Bd, "ids", ids)
    seen = []
    monkeypatch.setattr(
        cron,
        "nag_closed_tasks",
        lambda rows, beads, lead, team, **kw: (
            seen.append((rows, beads, lead, team)) or []
        ),
    )
    assert cron.run(envelope()) == {"result": "pass-through"}
    assert batches == [["other-bead", "qa-task"]]
    assert [task["task_id"] for task in seen[0][0]] == ["qa-task", "other-task"]
    assert seen[0][2:] == ("lead", "team")


def test_tick_shares_deadline_with_ready_and_closed_bead_reads(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    monkeypatch.setattr(cron.time, "monotonic", lambda: 100.0)
    seen = []

    class FakeBd:
        def __init__(self, cwd, *, deadline=None):
            self.deadline = deadline

        def ready(self, phase):
            seen.append(("ready", self.deadline))
            return []

        def ids(self, ids):
            seen.append(("ids", self.deadline))
            assert ids == ["t1"]
            return []

    def close_parents(phase, root, *, deadline):
        seen.append(("parents", deadline))

    def atm(args, deadline, **kwargs):
        seen.append(("atm", deadline))
        return [{"state": "active", "task_id": "t1"}]

    monkeypatch.setattr(cron, "Bd", FakeBd)
    monkeypatch.setattr(cron, "close_parents", close_parents)
    monkeypatch.setattr(cron, "_atm", atm)
    monkeypatch.setattr(cron, "nag_closed_tasks", lambda *args, **kwargs: [])
    monkeypatch.setattr(cron, "assign_actions", lambda *args, **kwargs: ([], []))
    assert cron.run(envelope()) == {"result": "pass-through"}
    assert seen == [
        ("parents", 128.0),
        ("ready", 128.0),
        ("atm", 128.0),
        ("ids", 128.0),
    ]
