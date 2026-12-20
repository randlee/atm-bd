"""The copied atm-bd-orchestration queues (bead abd-phase-d.21), driven by a fixed fake runner.

Adapted from atm-bd-orchestration @9ab8be433 apps/atm-bd-console/tests/test_queues.py; the
sanity-stage rows are left out because the copy drops that stage.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd.orchestration import config, queues
from atm_bd.orchestration.command import Output
from atm_bd.orchestration.result import CommandFailed, Err, Ok, Timeout

NOW = datetime(2026, 10, 19, 12, 0, tzinfo=UTC)
ROOT = "atm-phase-bj"
REAL_CALLER = config.phase_caller
READY = {"dev-ready", "plan-review", "qa-ready", "fix-ready", "finding-minor", "finding-important", "other-ready"}


@pytest.fixture(autouse=True)
def phase_caller(monkeypatch):
    """Fixture repositories have no phase file; the caller tests below read a real one."""
    monkeypatch.setattr(config, "phase_caller", lambda root, phase: Ok(config.Caller("phase-team", "phase-lead")))


def bead(ident: str, stage: str, *, status: str = "open", parent: str | None = None, **extra):
    stamp = "2026-10-19T11:00:00Z"
    labels = [f"stage:{stage}"]
    return {"id": ident, "title": ident, "status": status, "labels": labels, "parent": parent, "priority": 2} | {
        "created_at": stamp,
        "updated_at": stamp,
        **extra,
    }


def fixture_rows():
    blocks = [{"issue_id": "blocked", "depends_on_id": "prereq", "type": "blocks"}]
    return [
        bead(ROOT, "root", metadata={"integration_branch": "integrate/phase-bj"}),
        bead("sprint-empty", "sprint", parent=ROOT),
        bead("dev-flight", "dev", parent=ROOT),
        bead("dev-stalled", "dev", parent=ROOT),
        bead("dev-ready", "dev", parent=ROOT, metadata={"difficulty": "hard"}),
        bead("plan-review", "plan-review", parent=ROOT),
        bead("qa-ready", "qa", parent=ROOT),
        bead("fix-ready", "fix", parent=ROOT, metadata={"finding_ref": "F-9", "round": 2, "filed_by": "qa"}),
        bead("finding-minor", "finding", parent=ROOT, metadata={"severity": "minor", "reviewer": "qa"}),
        bead("finding-important", "finding", parent=ROOT, metadata={"severity": "important", "reviewer": "qa"}),
        bead("other-ready", "other", parent=ROOT),
        bead("claimed", "dev", status="in_progress", parent=ROOT, started_at="2026-10-19T10:00:00Z"),
        bead("prereq", "dev", parent=ROOT),
        bead("blocked", "dev", parent=ROOT, dependencies=blocks),
    ]


def task(ident: str, *, reminders: int = 0):
    return {
        "task_id": ident,
        "assignee": "dev",
        "state": "active",
        "reminder_count": reminders,
        "assigned_at": "2026-10-19T10:00:00Z",
    }


def fixed_runner(seen=None):
    closed_rows = [bead("dev-closed", "dev", status="closed", closed_at="2026-10-19T11:30:00Z")]
    phase_rows = fixture_rows() + closed_rows
    ready_rows = [row for row in phase_rows if row["id"] in READY]
    task_rows = [task("dev-flight"), task("dev-stalled", reminders=3), task("dev-closed"), task("other-phase.1")]
    calls = []

    def run(argv, fix, *, cwd=None, env=None, **kwargs):
        calls.append((list(argv), cwd))
        if seen is not None:
            seen.append((argv[0], env))
        if argv[:4] == ["bd", "--readonly", "list", "--all"]:
            rows = phase_rows
        elif argv[:3] == ["bd", "--readonly", "ready"]:
            rows = ready_rows
        elif argv[:4] == ["atm", "task", "list", "--all"]:
            rows = task_rows
        else:
            raise AssertionError(f"unexpected source command: {argv}")
        return Ok(Output(0, json.dumps(rows)))

    return run, calls


HOST = "host: load 1.0 on 8 cores (12%) · disk 9.0 GB free of 90 GB (10%)"


def args(**extra):
    return SimpleNamespace(
        **{
            "phase": None,
            "root": ROOT,
            "stack": False,
            "json": False,
            "all": False,
            "min_age": 0,
            "state_file": None,
            **extra,
        }
    )


def report(repo: Path, runner=None):
    runner, calls = (runner, []) if runner else fixed_runner()
    return queues.build(args(), repo, now=NOW, runner=runner, host=lambda: HOST), calls


def test_build_classifies_each_queue_from_fixed_json_with_two_phase_scoped_bd_reads(tmp_path: Path):
    result, calls = report(tmp_path)
    assert result["unavailable"] == [] and result["host"] == HOST
    q = result["queues"]
    assert [row["id"] for row in q["in_flight"]] == ["dev-flight"]
    assert [row["id"] for row in q["task_stalled"]] == ["dev-stalled"]
    assert [row["id"] for row in q["task_bead_closed"]] == ["dev-closed"]
    assert [row["id"] for row in q["claimed_no_task"]] == ["claimed"]
    assert [row["id"] for row in q["container_closable"]] == ["sprint-empty"]
    assert [row["id"] for row in q["needs_plan_review"]] == ["plan-review"]
    assert [row["id"] for row in q["needs_dev"]] == ["dev-ready"]
    assert [row["id"] for row in q["needs_qa"]] == ["qa-ready"]
    assert [row["id"] for row in q["needs_fix"]] == ["fix-ready"]
    assert [row["id"] for row in q["minor_backlog"]] == ["finding-minor"]
    assert [row["id"] for row in q["needs_finding_fix"]] == ["finding-important"]
    assert [row["id"] for row in q["ready_other"]] == ["other-ready"]
    assert [row["id"] for row in q["not_ready"]] == ["blocked", "prereq"]
    scoped = ["-l", "phase-bj", "--exclude-label", "anchor", "-n", "0", "--json"]
    # All three run in parallel; nothing else is read, and every bd read carries the phase label.
    assert sorted(argv for argv, _ in calls) == sorted(
        [
            ["bd", "--readonly", "list", "--all", *scoped],
            ["bd", "--readonly", "ready", *scoped],
            ["atm", "task", "list", "--all", "--json", "--team", "phase-team", "--as", "phase-lead"],
        ]
    )
    assert all(cwd == tmp_path for _, cwd in calls)


def test_cron_is_edge_triggered_and_rearms_after_a_row_leaves(tmp_path: Path):
    result, _ = report(tmp_path)
    state = tmp_path / "queues.json"
    first = queues.cron(result, state, 0, now=NOW)
    assert first is not None and {row["id"] for row in first["rows"]} >= {"dev-ready", "fix-ready"}
    assert queues.cron(result, state, 0, now=NOW) is None
    empty = {**result, "queues": {key: [] for key in result["queues"]}}
    assert queues.cron(empty, state, 0, now=NOW) is None
    assert queues.cron(result, state, 0, now=NOW) is not None


def test_the_phase_decides_team_and_identity_not_the_callers_env(monkeypatch, tmp_path: Path):
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd" / "phase-bj.toml").write_text('phase-lead = "comps"\nteam = "sc-compose"\n')
    monkeypatch.setattr(config, "phase_caller", REAL_CALLER)
    monkeypatch.setenv("ATM_TEAM", "hermes")
    monkeypatch.setenv("ATM_IDENTITY", "omega-prime")
    monkeypatch.setenv("BEADS_DIR", "/elsewhere")
    seen: list = []
    run, calls = fixed_runner(seen)
    queues.build(args(), tmp_path, now=NOW, runner=run, host=lambda: HOST)
    assert next(argv for argv, _ in calls if argv[0] == "atm") == [
        "atm",
        "task",
        "list",
        "--all",
        "--json",
        "--team",
        "sc-compose",
        "--as",
        "comps",
    ]
    assert all("BEADS_DIR" not in env for _, env in seen)
    atm_env = next(env for program, env in seen if program == "atm")
    assert (atm_env["ATM_TEAM"], atm_env["ATM_IDENTITY"]) == ("sc-compose", "comps")


def failing(program: str, error):
    """The fixed runner, except every `program` call returns `error` (a Timeout or CommandFailed)."""
    run, calls = fixed_runner()

    def runner(argv, fix, **kwargs):
        if argv[0] == program:
            calls.append((list(argv), kwargs.get("cwd")))
            return Err(error(tuple(argv), fix))
        return run(argv, fix, **kwargs)

    return runner, calls


def bd_timeout(argv, fix):
    return Timeout("timeout", argv, 20, fix)


def connection_refused(argv, fix):
    return CommandFailed("command_failed", argv, 1, "Error: dial tcp 127.0.0.1:3307: connection refused", fix)


def cache_file(repo: Path) -> Path:
    return repo / ".atm-bd" / "bead-queues" / f"{ROOT}.beads.json"


def counts(result):
    unknown = set(result["unknown_queues"])
    return {key: "?" if key in unknown else len(rows) for key, rows in result["queues"].items()}


def test_success_overwrites_the_cache_whole_and_ignores_the_folder(tmp_path: Path):
    cache_file(tmp_path).parent.mkdir(parents=True)
    cache_file(tmp_path).write_text(json.dumps({"beads": [{"id": "old-row"}], "stale_key": 1, "read_at": "then"}))
    report(tmp_path)
    cached = json.loads(cache_file(tmp_path).read_text())
    assert set(cached) == {"schema", "root", "read_at", "beads", "ready"}
    assert cached["read_at"] == "2026-10-19T12:00:00Z" and "old-row" not in {row["id"] for row in cached["beads"]}
    assert {row["id"] for row in cached["beads"]} == {row["id"] for row in fixture_rows()} | {"dev-closed"}
    assert sorted(path.name for path in cache_file(tmp_path).parent.iterdir()) == [".gitignore", f"{ROOT}.beads.json"]


def test_bd_timeout_with_cache_builds_queues_from_it_with_live_tasks_overlaid(tmp_path: Path, capsys):
    report(tmp_path)  # a good read leaves the cache
    fresh, _ = report(tmp_path)
    cached = json.loads(cache_file(tmp_path).read_text())
    cached["read_at"] = "2026-10-19T11:00:00Z"
    claimed = next(row for row in cached["beads"] if row["id"] == "dev-ready")
    claimed["status"] = "closed"  # the cache says closed; the live ATM task below says in flight
    cache_file(tmp_path).write_text(json.dumps(cached))
    run, calls = failing("bd", bd_timeout)
    live = fixed_runner()[0]

    def runner(argv, fix, **kwargs):
        if argv[0] == "atm":
            return Ok(Output(0, json.dumps([task("dev-flight"), task("dev-stalled", reminders=3), task("dev-ready")])))
        return run(argv, fix, **kwargs)

    assert queues.main(args(), repo_root=tmp_path, runner=runner, now=NOW, host=lambda: HOST) == queues.PARTIAL
    out = capsys.readouterr().out.splitlines()
    assert "STALE: bead states as of 2026-10-19T11:00:00Z" in out[0]
    assert (
        out[1] == HOST
        and out[2].startswith("ALERT bd unavailable: bd --readonly list")
        and "timed out after 20s" in out[2]
    )
    result, _ = report(tmp_path, runner)
    assert [row["id"] for row in result["queues"]["in_flight"]] == ["dev-flight", "dev-ready"]
    assert result["unknown_queues"] == [] and counts(result)["needs_qa"] == counts(fresh)["needs_qa"]
    assert (
        json.loads(cache_file(tmp_path).read_text())["read_at"] == "2026-10-19T11:00:00Z"
    )  # a failed read never writes
    assert live and all(argv[:2] == ["bd", "--readonly"] for argv, _ in calls)


def test_bd_failure_without_cache_shows_question_marks_and_task_counts(tmp_path: Path, capsys):
    runner, _ = failing("bd", connection_refused)
    result, _ = report(tmp_path, runner)
    assert counts(result)["needs_dev"] == "?" and counts(result)["task_bead_closed"] == "?"
    assert counts(result)["in_flight"] == 0  # fixture task ids are not <root>.<n>

    def runner_named(argv, fix, **kwargs):
        if argv[0] == "atm":
            return Ok(Output(0, json.dumps([task(f"{ROOT}.1"), task(f"{ROOT}.2", reminders=3), task("other-phase.1")])))
        return runner(argv, fix, **kwargs)

    assert queues.main(args(), repo_root=tmp_path, runner=runner_named, now=NOW, host=lambda: HOST) == queues.PARTIAL
    out = capsys.readouterr().out
    assert "NO bead states (no cache)" in out and "connection refused" in out
    assert "  In flight (ATM task open)                      1" in out
    assert "  Dev ready -> needs dispatch                    ?" in out
    assert not cache_file(tmp_path).exists()


def test_atm_failure_keeps_bead_queues_and_alerts_once(tmp_path: Path, capsys):
    runner, _ = failing("atm", connection_refused)
    assert queues.main(args(), repo_root=tmp_path, runner=runner, now=NOW, host=lambda: HOST) == queues.PARTIAL
    out = capsys.readouterr().out
    assert out.count("ALERT") == 1 and "ALERT atm unavailable: atm task list" in out
    result, _ = report(tmp_path, runner)
    assert result["unknown_queues"] == sorted(queues.ATM_QUEUES) and counts(result)["needs_qa"] == 1


def test_nothing_usable_exits_2_and_json_names_what_was_not_read(tmp_path: Path, capsys):
    def down(argv, fix, **kwargs):
        return Err(connection_refused(tuple(argv), fix))

    assert queues.main(args(), repo_root=tmp_path, runner=down, now=NOW, host=lambda: HOST) == queues.FAILED
    capsys.readouterr()
    state = tmp_path / "state.json"
    state.write_text(json.dumps({"reported": ["needs_dev:dev-ready"]}))
    assert (
        queues.main(args(json=True, state_file=str(state)), repo_root=tmp_path, runner=down, now=NOW, host=lambda: HOST)
        == queues.FAILED
    )
    out = json.loads(capsys.readouterr().out)
    assert out["rows"] == [] and {item["source"] for item in out["unavailable"]} == {"bd", "atm"}
    assert all(item["fix"] for item in out["unavailable"]) and "needs_dev" in out["unknown_queues"]
    assert json.loads(state.read_text())["reported"] == ["needs_dev:dev-ready"]  # unread rows keep their state


def test_complete_run_exits_0(tmp_path: Path, capsys):
    assert queues.main(args(), repo_root=tmp_path, runner=fixed_runner()[0], now=NOW, host=lambda: HOST) == 0
    assert "ALERT" not in capsys.readouterr().out


def test_sprint_blocker_outside_the_phase_is_named_and_readiness_comes_from_bd_ready(tmp_path: Path):
    blocks = [{"issue_id": "sprint-x", "depends_on_id": "elsewhere-7", "type": "blocks"}]
    rows = [
        bead(ROOT, "root"),
        bead("sprint-x", "sprint", parent=ROOT, dependencies=blocks),
        bead("sprint-x.dev", "dev", parent="sprint-x"),
    ]

    def runner_for(ready):
        def run(argv, fix, **kwargs):
            data = {"list": rows, "ready": [row for row in rows if row["id"] in ready], "task": []}[argv[2]]
            return Ok(Output(0, json.dumps(data)))

        return run

    blocked, _ = report(tmp_path, runner_for(set()))
    assert next((row["id"], row["detail"]) for row in blocked["queues"]["not_ready"]) == (
        "sprint-x",
        "blocked by elsewhere-7 (outside phase)",
    )
    freed, _ = report(tmp_path, runner_for({"sprint-x", "sprint-x.dev"}))
    assert [(row["id"], row["detail"]) for row in freed["queues"]["not_ready"]] == [
        ("sprint-x", "open children sprint-x.dev")
    ]
