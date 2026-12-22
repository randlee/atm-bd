from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from atm_bd import command, cron_collect
from atm_bd.collectors import Result
from atm_bd.command import CommandFailed, Err, Ok, Output, Timeout
from atm_bd.ready import ready_ids

from .hook_support import ROOT, load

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
        "issue_type": "task",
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
    (tmp_path / ".atm-bd/phase-p1.toml").write_text('root = "abd-phase-p1"\n')
    (tmp_path / "profile.toml").write_text('close_types = ["molecule", "task"]\n')
    real_collect = cron.bd.collect
    monkeypatch.setattr(
        cron.bd,
        "collect",
        lambda *a, **k: real_collect(*a, runner=command.run_result, **k),
    )
    monkeypatch.setattr(cron, "ROOT", tmp_path)
    monkeypatch.setattr(cron, "close_parents", lambda *_args, **_kwargs: ([], []))
    monkeypatch.setattr(
        command,
        "run_result",
        lambda args, fix, **_: Ok(
            Output(
                0,
                json.dumps(
                    []
                    if args[1] == "task"
                    else {"members": [{"name": "dev"}, {"name": "qa"}]}
                ),
            )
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


@pytest.mark.records("REQ-ABD-0099")
def test_ready_and_parent_queries_are_exactly_phase_scoped(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    rows = [
        bead("in", assignee="dev"),
        bead("anchor", assignee="dev"),
        bead("unassigned"),
    ]
    rows[1]["labels"] = ["phase-p1", "anchor"]
    seen = []

    def read(self, args):
        seen.append(args)
        return rows

    def fake(args, fix, **kw):
        if args[0] == "bd":
            seen.append(args)
            return Ok(
                Output(
                    0,
                    json.dumps(
                        [r for r in rows if "anchor" not in r.get("labels", [])]
                    ),
                )
            )
        return Ok(
            Output(
                0,
                json.dumps([] if args[1] == "task" else {"members": [{"name": "dev"}]}),
            )
        )

    monkeypatch.setattr(command, "run_result", fake)
    result = cron.run(envelope())
    assert [a["request"]["task_id"] for a in result["atm-action"]] == ["in"]
    assert seen == [
        [
            "bd",
            "--readonly",
            "list",
            "--all",
            "-l",
            "phase-p1",
            "--exclude-label",
            "anchor",
            "-n",
            "0",
            "--json",
        ]
    ]


def test_dev_assignment_does_not_read_phase_provider(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    (tmp_path / ".atm-bd/atm-bd-lite/templates/dev.xml.j2").write_text("{{ task_id }}")
    (tmp_path / ".atm-bd").mkdir(exist_ok=True)
    (tmp_path / ".atm-bd/phase-p1.toml").write_text(
        'root = "abd-phase-p1"\n[provider]\ncreate = "invalid config"\n'
    )
    monkeypatch.chdir(tmp_path)
    row = bead("dev", assignee="dev", metadata={"template": "templates/dev.xml.j2"})
    monkeypatch.setattr(cron.bd, "collect", lambda *a, **k: Result({"rows": [row]}))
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
    monkeypatch.setattr(cron.time, "monotonic", lambda: 100.0)
    seen = []

    def close(rows, root, *, deadline=None, **kwargs):
        seen.append(("close", deadline))
        return [], []

    def assign(*args, deadline=None, **kwargs):
        seen.append(("assign", deadline))
        return [], []

    def read(self, args):
        seen.append(("list", self.deadline))
        return []

    monkeypatch.setattr(cron, "close_parents", close)
    monkeypatch.setattr(cron, "assign_actions", assign)
    monkeypatch.setattr(
        cron.bd,
        "collect",
        lambda *a, **k: Result(
            {"rows": read(type("Ctx", (), {"deadline": k["deadline"]})(), [])}
        ),
    )
    assert cron.run(envelope()) == {"result": "pass-through"}
    assert seen == [("list", 128.0), ("close", 128.0), ("assign", 128.0)]


@pytest.mark.records("REQ-ABL-0045")
@pytest.mark.parametrize("cached", [True, False])
def test_failed_list_uses_cache_or_reports_once(tmp_path, monkeypatch, cached):
    setup_template(tmp_path, monkeypatch)
    path = cron.bd.cache_path(tmp_path, "abd-phase-p1")
    if cached:
        path.parent.mkdir(parents=True)
        path.write_text(
            json.dumps(
                {
                    "rows": [bead("task", assignee="dev")],
                    "read_at": "2026-01-01T00:00:00+00:00",
                }
            )
        )
    real = command.run_result
    calls = []

    def fail(args, fix, **kwargs):
        if args[0] == "bd":
            calls.append(args)
            return Err(
                CommandFailed(
                    "command_failed", tuple(args), 1, "controlled failure", fix
                )
            )
        return real(args, fix, **kwargs)

    monkeypatch.setattr(command, "run_result", fail)
    result = cron.run(envelope())
    assert len(calls) == 1 and "ready" not in calls[0]
    assert result["result"] == ("handled" if cached else "pass-through")
    assert len(result["cron-output"]) == 1
    assert " ".join(calls[0]) in result["cron-output"][0]["body"]
    assert "bd doctor" in result["cron-output"][0]["body"]
    assert bool(result.get("atm-action")) == cached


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
    monkeypatch.setattr(
        cron.bd, "collect", lambda *a, **k: Result({"rows": [broken, good]})
    )
    result = cron.run(envelope())
    assert [a["request"]["task_id"] for a in result["atm-action"]] == ["good"]
    assert (
        "skipped broken: controlled template failure"
        in result["cron-output"][0]["body"]
    )


def test_phase_end_graph_has_parallel_reviews_and_gated_completion():
    import subprocess
    import tomllib

    path = ROOT / "formulas/phase-end.formula.toml.j2"
    result = subprocess.run(
        [
            "sc-compose",
            "render",
            "--root",
            str(path.parents[1]),
            "--file",
            "formulas/phase-end.formula.toml.j2",
            "--var-file",
            str(Path(__file__).parent / "phase-end-examples.json"),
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


@pytest.mark.records("REQ-ABD-0092")
def test_real_bd_ready_matches_phase_list(tmp_path):
    import os
    import subprocess

    executable = os.environ.get("ATM_TEST_BD")
    if not executable:
        pytest.skip(
            "ATM_TEST_BD must point to an isolated bd for the real-bd ready comparison"
        )
    home = tmp_path / "home"
    home.mkdir()
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("BEADS_", "DOLT_", "BD_"))
    }
    env.update(HOME=str(home), ATM_HOME=str(home), BEADS_ACTOR="test")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, env=env, check=True)

    def bd(*args):
        result = subprocess.run(
            [executable, *args],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        assert result.returncode == 0, result.stderr
        return (
            json.loads(result.stdout)
            if args[0] != "init" and result.stdout.strip()
            else None
        )

    try:
        init = ["init", "--non-interactive", "--prefix", "test", "--json"]
        bd(*init)
        for name, labels, extra in (
            ("open", "phase-p1", ()),
            ("busy", "phase-p1", ("--status", "in_progress")),
            ("deferred", "phase-p1", ("--status", "deferred")),
            ("blocker", "phase-p1", ()),
            ("blocked", "phase-p1", ()),
            ("closed", "phase-p1", ()),
            ("unblocked", "phase-p1", ()),
            ("parent", "phase-p1", ()),
            ("parent.1", "phase-p1", ("--parent", "test-parent")),
            ("anchor", "phase-p1,anchor", ()),
            ("other", "phase-p2", ()),
        ):
            bd(
                "create",
                *(("--id", f"test-{name}") if "--parent" not in extra else ()),
                "--title",
                name,
                "-l",
                labels,
                *extra,
                "--json",
            )
        bd("dep", "add", "test-blocked", "test-blocker", "--json")
        bd("dep", "add", "test-unblocked", "test-closed", "--json")
        bd("close", "test-closed", "--reason", "fixture", "--json")
        rows = bd("list", "-l", "phase-p1", "--all", "-n", "0", "--json")
        ready = ready_ids(rows, datetime.now(UTC))
        derived = {
            r["id"] for r in rows if r["id"] in ready and "anchor" not in r["labels"]
        }
        expected = bd(
            "ready", "-l", "phase-p1", "--exclude-label", "anchor", "-n", "0", "--json"
        )
        assert derived == {row["id"] for row in expected}
    finally:
        if not os.environ.get("ATM_TEST_BD"):
            subprocess.run(
                [executable, "dolt", "stop"],
                cwd=tmp_path,
                env=env,
                capture_output=True,
                timeout=30,
                check=False,
            )


def test_nags_only_closed_beads_from_phase_list(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    (tmp_path / ".atm-bd/phase-p1.toml").write_text(
        'root = "abd-phase-p1"\nphase-lead = "lead"\n'
    )
    tasks = [
        {"task_id": "qa-task", "assignee": "qa", "state": "active"},
        {
            "task_id": "other-task",
            "bead_id": "other-bead",
            "assignee": "dev",
            "state": "assigned",
        },
    ]
    phase_rows = [
        {"id": "qa-task", "status": "closed", "closed_at": "2026-01-01T00:00:00Z"}
    ]
    monkeypatch.setattr(cron, "json_call", lambda args, team, deadline: tasks)
    monkeypatch.setattr(
        cron.bd, "collect", lambda *a, **k: Result({"rows": phase_rows})
    )
    seen = []
    monkeypatch.setattr(
        cron,
        "nag_closed_tasks",
        lambda rows, beads, lead, team, **kw: (
            seen.append((rows, beads, lead, team)) or []
        ),
    )
    assert cron.run(envelope()) == {"result": "pass-through"}
    assert seen == [(tasks, phase_rows, "lead", "team")]


def test_one_phase_read_shares_the_tick_deadline(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    monkeypatch.setattr(cron.time, "monotonic", lambda: 100.0)
    seen = []

    class FakeBd:
        def __init__(self, cwd, *, deadline=None):
            self.deadline = deadline

        def phase(self, phase, *, include_closed, include_anchors):
            assert phase == "p1" and include_closed and include_anchors
            seen.append(
                (
                    ["list", "-l", "phase-p1", "--all", "-n", "0", "--json"],
                    self.deadline,
                )
            )
            return []

    def close_parents(rows, root, *, deadline, **kwargs):
        seen.append(("parents", deadline))
        return [], []

    def atm(args, team, deadline, **kwargs):
        seen.append(("atm", deadline))
        return [{"state": "active", "task_id": "t1"}]

    monkeypatch.setattr(
        cron.bd,
        "collect",
        lambda phase, root, repo, **kw: Result(
            {
                "rows": FakeBd(repo, deadline=kw["deadline"]).phase(
                    phase, include_closed=True, include_anchors=True
                )
            }
        ),
    )
    monkeypatch.setattr(cron, "close_parents", close_parents)
    monkeypatch.setattr(cron, "json_call", atm)
    monkeypatch.setattr(cron, "nag_closed_tasks", lambda *args, **kwargs: [])
    monkeypatch.setattr(cron, "assign_actions", lambda *args, **kwargs: ([], []))
    assert cron.run(envelope()) == {"result": "pass-through"}
    assert seen == [
        (["list", "-l", "phase-p1", "--all", "-n", "0", "--json"], 128.0),
        ("parents", 128.0),
        ("atm", 128.0),
    ]


def test_tick_reads_once_and_skips_bad_bead_in_list_order(tmp_path, monkeypatch):
    setup_template(tmp_path, monkeypatch)
    rows = [
        bead("parent"),
        bead("parent.1", parent="parent", status="closed"),
        bead("later-priority", assignee="dev", priority=4),
        bead("bad", assignee="dev", metadata={"template": "missing.xml.j2"}),
        bead("earlier-priority", assignee="qa", priority=0),
    ]
    calls = []

    class FakeBd:
        def __init__(self, cwd, *, deadline=None):
            pass

        def phase(self, phase, *, include_closed, include_anchors):
            assert phase == "p1" and include_closed and include_anchors
            calls.append(
                ("read", ["list", "-l", "phase-p1", "--all", "-n", "0", "--json"])
            )
            return rows

        def close(self, ident):
            calls.append(("close", ident))

    monkeypatch.setattr(
        cron.bd,
        "collect",
        lambda phase, root, repo, **kw: Result(
            {
                "rows": FakeBd(repo).phase(
                    phase, include_closed=True, include_anchors=True
                )
            }
        ),
    )
    monkeypatch.setattr(cron_collect, "Bd", FakeBd)
    monkeypatch.setattr(cron, "close_parents", cron_collect.close_parents)
    reply = cron.run(envelope())
    assert calls == [
        ("read", ["list", "-l", "phase-p1", "--all", "-n", "0", "--json"]),
        ("close", "parent"),
    ]
    assert [a["request"]["task_id"] for a in reply["atm-action"]] == [
        "later-priority",
        "earlier-priority",
    ]
    assert any("skipped bad" in out["body"] for out in reply["cron-output"])


def test_worktree_map_uses_one_git_call_and_tick_deadline(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(cron_collect.time, "monotonic", lambda: 100.0)

    def fake(args, fix, *, cwd=None, timeout_s=None):
        calls.append((args, cwd, timeout_s))
        return Ok(
            Output(
                0,
                "worktree /tmp/first path\nHEAD abc\nbranch refs/heads/fix/a\n\nworktree /tmp/detached\nHEAD def\ndetached\n\nworktree /tmp/second\nbranch refs/heads/main\n",
            )
        )

    monkeypatch.setattr(command, "run_result", fake)
    assert cron_collect.worktrees_by_branch(tmp_path, 128.0) == {
        "fix/a": "/tmp/first path",
        "main": "/tmp/second",
    }
    assert calls == [
        (
            ["git", "-C", str(tmp_path), "worktree", "list", "--porcelain"],
            tmp_path,
            28.0,
        )
    ]


def test_worktree_path_is_template_info_and_never_blocks_dispatch(
    tmp_path, monkeypatch
):
    setup_template(tmp_path, monkeypatch)
    monkeypatch.setattr(cron.time, "monotonic", lambda: 100.0)
    rows = [
        bead("good", assignee="dev", metadata={"branch": "fix/good"}),
        bead("missing", assignee="qa", metadata={"branch": "fix/missing"}),
    ]
    monkeypatch.setattr(cron.bd, "collect", lambda *a, **k: Result({"rows": rows}))
    seen = []
    monkeypatch.setattr(
        cron_collect,
        "worktrees_by_branch",
        lambda repo, deadline: (
            seen.append((repo, deadline)) or {"fix/good": "/tmp/good tree"}
        ),
    )
    result = cron.run(envelope())
    assert seen == [(tmp_path, 128.0)]
    values = result["atm-action"][0]["request"]["message_source"]["Template"][
        "explicit_values"
    ]
    assert values["worktree_path"] == "/tmp/good tree"
    assert len(result["atm-action"]) == 2
    missing = result["atm-action"][1]["request"]["message_source"]["Template"][
        "explicit_values"
    ]
    assert "worktree_path" not in missing
    assert not result.get("cron-output")


@pytest.mark.parametrize(
    "error",
    [
        CommandFailed("command_failed", ("git",), 127, "missing git", ""),
        CommandFailed("command_failed", ("git",), 1, "git failed", ""),
        Timeout("timeout", ("git",), 1, ""),
    ],
)
def test_git_failure_still_dispatches(tmp_path, monkeypatch, error):
    setup_template(tmp_path, monkeypatch)
    monkeypatch.setattr(
        cron.bd,
        "collect",
        lambda *a, **k: Result(
            {"rows": [bead("task", assignee="dev", metadata={"branch": "fix/a"})]}
        ),
    )
    real = command.run_result

    def fail_git(args, fix, **kwargs):
        return Err(error) if args[0] == "git" else real(args, fix, **kwargs)

    monkeypatch.setattr(command, "run_result", fail_git)
    result = cron.run(envelope())
    values = result["atm-action"][0]["request"]["message_source"]["Template"][
        "explicit_values"
    ]
    assert "worktree_path" not in values


@pytest.mark.records("REQ-ABD-0092")
@pytest.mark.parametrize("cleared,expected", [([], False), (["outside"], True)])
def test_cron_uses_collector_cleared_for_external_blocker(
    tmp_path, monkeypatch, cleared, expected
):
    setup_template(tmp_path, monkeypatch)
    row = bead("task", assignee="dev")
    row["dependencies"] = [
        {"issue_id": "task", "depends_on_id": "outside", "type": "blocks"}
    ]
    monkeypatch.setattr(
        cron.bd, "collect", lambda *a, **kw: Result({"rows": [row], "cleared": cleared})
    )
    seen = []
    monkeypatch.setattr(
        cron, "close_parents", lambda *a, **kw: (seen.append(kw["cleared"]) or [], [])
    )
    result = cron.run(envelope())
    assert bool(result.get("atm-action")) is expected
    assert seen == [cleared]
