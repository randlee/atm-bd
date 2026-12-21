"""queues over the collectors, driven by a fixed fake runner and injected git/host collectors: no timing.

Adapted from atm-bd-orchestration @9ab8be433 apps/atm-bd-console/tests/test_queues.py; the
sanity-stage rows are left out because the copy drops that stage.
"""

from __future__ import annotations

import json
import re
import threading
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd.collectors import Failure, Result
from atm_bd.orchestration import config, queues
from atm_bd.orchestration.command import Output
from atm_bd.orchestration.result import CommandFailed, Err, Ok, Timeout

NOW = datetime(2026, 10, 19, 12, 0, tzinfo=UTC)
ROOT = "atm-phase-bj"
REAL_CALLER = config.phase_caller
READY = {"dev-ready", "plan-review", "qa-ready", "fix-ready", "finding-minor", "finding-important", "other-ready"}
HOST = {"load": 1.0, "cores": 4, "load_pct": 25, "disks": []}
GIT = {
    "trunk": "origin/integrate/phase-bj",
    "state": "open",
    "landing": None,
    "layers": [],
    "forks": [],
    "merged": [],
    "issues": [],
}


@pytest.fixture(autouse=True)
def phase_caller(monkeypatch):
    """Fixture repositories have no phase file; the caller tests below read a real one."""
    monkeypatch.setattr(config, "phase_caller", lambda root, phase: Ok(config.Caller("phase-team", "phase-lead")))


def bead(ident: str, stage: str, *, status: str = "open", parent: str | None = None, **extra):
    stamp = "2026-10-19T11:00:00Z"
    labels = [f"stage:{stage}", "phase-bj"]
    return {"id": ident, "title": ident, "status": status, "labels": labels, "parent": parent, "priority": 2} | {
        "created_at": stamp,
        "updated_at": stamp,
        **extra,
    }


def fixture_rows(root_status: str = "open"):
    blocks = [{"issue_id": "blocked", "depends_on_id": "prereq", "type": "blocks"}]
    closed = {"closed_at": "2026-10-19T11:30:00Z", "close_reason": "done"} if root_status == "closed" else {}
    return [
        bead(ROOT, "root", status=root_status, metadata={"integration_branch": "integrate/phase-bj"}, **closed),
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
        bead("dev-closed", "dev", status="closed", parent=ROOT, closed_at="2026-10-19T11:30:00Z"),
    ]


def task(ident: str, *, reminders: int = 0):
    return {
        "task_id": ident,
        "assignee": "dev",
        "state": "active",
        "reminder_count": reminders,
        "assigned_at": "2026-10-19T10:00:00Z",
    }


def fixed_runner(seen=None, *, rows=None, ready=None, fail=(), show=None):
    """`fail`: program words ("list", "ready", "show", "atm") that answer with a failure."""
    rows = fixture_rows() if rows is None else rows
    ready_rows = [row for row in rows if row["id"] in (READY if ready is None else ready)]
    task_rows = [task("dev-flight"), task("dev-stalled", reminders=3), task("dev-closed")]
    calls = []

    def run(argv, fix, *, cwd=None, env=None, **kwargs):
        calls.append((list(argv), cwd))
        if seen is not None:
            seen.append((argv[0], env))
        word = "atm" if argv[0] == "atm" else argv[2]
        if word in fail:
            return Err(CommandFailed("command_failed", tuple(argv), 1, f"{word} down", fix))
        if argv[:3] == ["bd", "--readonly", "list"]:
            value = rows
        elif argv[:3] == ["bd", "--readonly", "ready"]:
            value = ready_rows
        elif argv[:3] == ["bd", "--readonly", "show"]:
            value = show if show is not None else [row for row in rows if row["id"] == ROOT]
        elif argv[:4] == ["atm", "task", "list", "--all"]:
            value = task_rows
        elif argv[:3] == ["atm", "cron", "list"]:
            value = []
        else:
            raise AssertionError(f"unexpected source command: {argv}")
        return Ok(Output(0, json.dumps(value)))

    return run, calls


def args(**extra):
    base = {"phase": None, "root": ROOT, "stack": False, "timeout": 30, "json": False, "all": False, "min_age": 10}
    return SimpleNamespace(**(base | {"state_file": None} | extra))


def phase_file(tmp_path):
    """--phase reads the integration branch from the phase file, so git needs nothing from bd."""
    (tmp_path / ".atm-bd").mkdir(exist_ok=True)
    (tmp_path / ".atm-bd" / "phase-bj.toml").write_text(
        f'root = "{ROOT}"\nplan = "p.jsonl"\nphase-lead = "lead"\nintegration_branch = "integrate/phase-bj"\n'
    )
    return args(phase="bj", root=None)


def inject(runner, **extra):
    return {
        "runner": runner,
        "collect_host": lambda paths: Result("host", HOST),
        "collect_git": lambda *a, **k: Result("git", GIT),
        "clock": lambda: 0.0,
        **extra,
    }


def report(tmp_path, **kwargs):
    runner, calls = fixed_runner(**kwargs)
    return queues.build(args(), tmp_path, now=NOW, **inject(runner)), calls


def test_build_classifies_each_queue_with_scoped_reads_only(tmp_path):
    result, calls = report(tmp_path)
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
    # Phase-m requirement 6 (every bd query filtered) and 3 (no readiness reads of its own): bd list, bd ready and,
    # with no cache file, bd show; nothing else.
    bd_calls = sorted(argv[2] for argv, _ in calls if argv[0] == "bd")
    assert bd_calls == ["list", "ready", "show"]
    assert all("phase-bj" in argv for argv, _ in calls if argv[0] == "bd" and argv[2] != "show")
    assert queues.exit_code(result) == queues.COMPLETE


def test_readiness_is_only_bd_ready(tmp_path):
    # Phase-m requirement 1: bd ready is the source of truth; a bead bd ready leaves out is not ready, whatever its edges.
    result, _ = report(tmp_path, ready=READY - {"dev-ready"})
    assert result["queues"]["needs_dev"] == []
    assert "dev-ready" in [row["id"] for row in result["queues"]["not_ready"]]


def test_cron_is_edge_triggered_and_rearms_after_a_row_leaves(tmp_path: Path):
    result, _ = report(tmp_path)
    state = tmp_path / "queues.json"
    first = queues.cron(result, state, 0, now=NOW)
    assert first is not None and {row["id"] for row in first["rows"]} >= {"dev-ready", "fix-ready"}
    assert queues.cron(result, state, 0, now=NOW) is None
    empty = {**result, "queues": {key: [] for key in result["queues"]}}
    assert queues.cron(empty, state, 0, now=NOW) is None
    assert queues.cron(result, state, 0, now=NOW) is not None


def test_json_names_every_unavailable_source_and_keeps_unread_queues(tmp_path):
    # Item 5: --json adds unavailable [{source, error, fix}]; an unread (None) queue never re-fires its rows.
    result, _ = report(tmp_path)
    state = tmp_path / "queues.json"
    queues.cron(result, state, 0, now=NOW)
    unread = {
        **result,
        "queues": {key: None for key in result["queues"]},
        "unavailable": [{"source": "bd", "error": "e", "fix": "f"}],
    }
    again = queues.cron(unread, state, 0, now=NOW)
    assert again == {key: unread[key] for key in ("schema", "generated_at", "root", "integration_branch")} | {
        "unavailable": [{"source": "bd", "error": "e", "fix": "f"}],
        "rows": [],
    }
    assert queues.cron(result, state, 0, now=NOW) is None


# #609, Rand: "the 'atm-bd queues' is required to always return an actionable result. if bd timeout occurs, the
# known results must be shown and a reasonable message displayed."
def test_bd_failure_shows_known_sections_and_exits_partial(tmp_path, capsys):
    runner, _ = fixed_runner(fail=("list", "ready", "show"))
    assert queues.main(phase_file(tmp_path), repo_root=tmp_path, now=NOW, **inject(runner)) == queues.PARTIAL
    out = capsys.readouterr().out.splitlines()
    host_line = next(i for i, line in enumerate(out) if line.startswith("host: "))
    assert out[host_line + 1].startswith("  ! bd: bd --readonly ") and "bd doctor" in out[host_line + 1]
    assert any(line.startswith("stack: 0 layers") for line in out)
    counts = dict(re.findall(r"^  (\S.*?)\s+(\d+|\?)  \S", "\n".join(out), re.MULTILINE))
    assert counts["Dev ready -> needs dispatch"] == "?"
    assert counts["In flight (ATM task open)"] == "0"  # ATM queues: only tasks whose id starts with "<root>."


def test_atm_counts_phase_tasks_when_bead_rows_are_unread():
    tasks = [task(f"{ROOT}.1"), task(f"{ROOT}.2", reminders=3), task("other-phase.1")]
    result = queues.classify(None, set(), tasks, ROOT, NOW)
    assert [row["id"] for row in result["in_flight"] or []] == [f"{ROOT}.1"]
    assert [row["id"] for row in result["task_stalled"] or []] == [f"{ROOT}.2"]
    assert result["needs_dev"] is None and result["task_bead_closed"] is None


def test_nothing_usable_exits_2(tmp_path, capsys):
    runner, _ = fixed_runner(fail=("list", "ready", "show", "atm"))
    assert queues.main(args(), repo_root=tmp_path, now=NOW, **inject(runner)) == queues.FAILED
    assert "! atm:" in capsys.readouterr().out


def test_git_does_not_wait_on_bd(tmp_path):
    # Rand 2026-12-20: git's reads run immediately; bd answers only after the git collector has started.
    started = threading.Event()
    runner, _ = fixed_runner()

    def slow_bd(argv, fix, **kwargs):
        if argv[0] == "bd":
            assert started.wait(30), "bd was asked to finish before git started"
        return runner(argv, fix, **kwargs)

    def collect_git(*a, **k):
        started.set()
        return Result("git", GIT)

    result = queues.build(phase_file(tmp_path), tmp_path, now=NOW, **inject(slow_bd, collect_git=collect_git))
    assert result["stack"] == GIT


def test_git_start_comes_lazily_from_bd_rows(tmp_path):
    rows = fixture_rows()
    rows[0]["metadata"]["base"] = "abc123"
    runner, _ = fixed_runner(rows=rows)
    seen = []

    def collect_git(trunk, base, repo, runner, start):
        seen.append((trunk, start()))
        return Result("git", GIT)

    queues.build(args(), tmp_path, now=NOW, **inject(runner, collect_git=collect_git))
    assert seen == [("origin/integrate/phase-bj", "abc123")]


def test_end_bead_base_commit_is_the_start_without_root_base():
    rows = [{"id": ROOT}, {"id": f"{ROOT}.end-review", "metadata": {"base_commit": "def456"}}]
    assert queues._start(rows, ROOT) == "def456"


def test_timeout_sets_the_bd_deadline(tmp_path):
    # Item 3: --timeout (default 30) from the start; each bd call gets the time left.
    seen = []
    runner, _ = fixed_runner()

    def timed(argv, fix, **kwargs):
        if argv[0] == "bd":
            seen.append(kwargs["timeout_s"])
        return runner(argv, fix, **kwargs)

    queues.build(args(timeout=12), tmp_path, now=NOW, **inject(timed, clock=lambda: 5.0))
    assert seen == [12.0, 12.0, 12.0]


def test_missing_root_exits_2_with_remedy(tmp_path, capsys):
    rows = [row for row in fixture_rows() if row["id"] != ROOT]
    ambiguous = "ambiguous issue ID"
    runner, _ = fixed_runner(rows=rows, fail=("show",))

    def run(argv, fix, **kwargs):
        if argv[2:3] == ["show"]:
            return Err(CommandFailed("command_failed", tuple(argv), 1, ambiguous, fix))
        return runner(argv, fix, **kwargs)

    assert queues.main(args(), repo_root=tmp_path, now=NOW, **inject(run)) == queues.FAILED
    out = capsys.readouterr().out
    assert "phase bj has no root bead atm-phase-bj: pour it, or restore it if it was removed" in out


def test_unlabeled_root_exits_2_naming_the_label_command(tmp_path, capsys):
    rows = [row for row in fixture_rows() if row["id"] != ROOT]
    runner, _ = fixed_runner(rows=rows, show=[{"id": ROOT, "labels": []}])
    assert queues.main(args(), repo_root=tmp_path, now=NOW, **inject(runner)) == queues.FAILED
    assert "bd update atm-phase-bj --add-label phase-bj" in capsys.readouterr().out


def test_undetermined_root_shows_known_sections_and_exits_3(tmp_path, capsys):
    rows = [row for row in fixture_rows() if row["id"] != ROOT]
    base, _ = fixed_runner(rows=rows)

    def run(argv, fix, **kwargs):
        if argv[2:3] == ["show"]:
            return Err(Timeout("timeout", tuple(argv), 30, fix))
        return base(argv, fix, **kwargs)

    assert queues.main(args(), repo_root=tmp_path, now=NOW, **inject(run)) == queues.PARTIAL
    out = capsys.readouterr().out
    assert "if it was never poured, pour it; if it lacks the label, run `bd update atm-phase-bj" in out
    assert "Dev ready -> needs dispatch" in out


def test_closed_phase_shows_the_full_table(tmp_path, capsys):
    # Phase-m requirement 13: a closed phase shows the same information as an open one.
    runner, _ = fixed_runner(rows=fixture_rows("closed"))
    assert queues.main(args(), repo_root=tmp_path, now=NOW, **inject(runner)) == queues.COMPLETE
    out = capsys.readouterr().out
    assert "phase bj is closed (closed 2026-10-19T11:30:00Z)\ntitle: atm-phase-bj\nclose reason: done" in out
    assert "Dev ready -> needs dispatch" in out and "stack: 0 layers" in out


def test_stale_and_computed_headers(tmp_path, capsys):
    cache = tmp_path / ".atm-bd" / "bead-queues" / f"{ROOT}.beads.json"
    cache.parent.mkdir(parents=True)
    cache.write_text(json.dumps({"rows": fixture_rows(), "read_at": "2026-10-19T09:00:00+00:00"}))
    runner, _ = fixed_runner(fail=("list", "ready"))
    assert queues.main(args(), repo_root=tmp_path, now=NOW, **inject(runner)) == queues.PARTIAL
    out = capsys.readouterr().out.splitlines()
    assert out[1:3] == ["STALE: rows as of 2026-10-19T09:00:00+00:00", "ready: computed (bd ready timed out)"]


def test_stack_flag_reads_github_layers(tmp_path):
    runner, _ = fixed_runner()
    seen = []

    def collect_github(trunk, layers, repo, runner):
        seen.append(trunk)
        return Result("github", {"mode": "github", "prs": {}, "issues": ["s/1: no open PR"]})

    result = queues.build(args(stack=True), tmp_path, now=NOW, **inject(runner, collect_github=collect_github))
    assert seen == ["origin/integrate/phase-bj"]
    assert result["queues"]["stack_incoherent"][0]["detail"] == "s/1: no open PR"


def test_git_failure_is_an_alert_not_a_stop(tmp_path):
    runner, _ = fixed_runner()
    failed = Result("git", failure=Failure("git", "git rev-parse: bad", "fetch origin"))
    result = queues.build(args(), tmp_path, now=NOW, **inject(runner, collect_git=lambda *a, **k: failed))
    assert result["unavailable"] == [{"source": "git", "error": "git rev-parse: bad", "fix": "fetch origin"}]
    assert queues.exit_code(result) == queues.PARTIAL


def test_the_phase_decides_team_and_identity_not_the_callers_env(monkeypatch, tmp_path: Path):
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd" / "phase-bj.toml").write_text('phase-lead = "comps"\nteam = "sc-compose"\n')
    monkeypatch.setattr(config, "phase_caller", REAL_CALLER)
    monkeypatch.setenv("ATM_TEAM", "hermes")
    monkeypatch.setenv("ATM_IDENTITY", "omega-prime")
    monkeypatch.setenv("BEADS_DIR", "/elsewhere")
    seen: list = []
    run, calls = fixed_runner(seen)
    queues.build(args(), tmp_path, now=NOW, **inject(run))
    task_call = next(argv for argv, _ in calls if argv[:3] == ["atm", "task", "list"])
    assert task_call == ["atm", "task", "list", "--all", "--json", "--team", "sc-compose", "--as", "comps"]
    assert all("BEADS_DIR" not in env for _, env in seen)
    atm_env = next(env for program, env in seen if program == "atm")
    assert (atm_env["ATM_TEAM"], atm_env["ATM_IDENTITY"]) == ("sc-compose", "comps")


def test_missing_root_still_shows_every_known_section(tmp_path, capsys):
    # Coordinator: the error line first, then host, alerts, stack and the queue table; exit 2 stays.
    rows = [row for row in fixture_rows() if row["id"] != ROOT]
    runner, _ = fixed_runner(rows=rows, show=[{"id": f"{ROOT}.1"}])
    assert queues.main(phase_file(tmp_path), repo_root=tmp_path, now=NOW, **inject(runner)) == queues.FAILED
    out = capsys.readouterr().out.splitlines()
    assert out[1] == "phase bj has no root bead atm-phase-bj: pour it, or restore it if it was removed"
    assert out[2].startswith("host: ") and any(line.startswith("stack: 0 layers") for line in out)
    assert any(line.startswith("  In flight (ATM task open)") for line in out)


def test_closed_state_comes_from_bd_show_when_list_failed_without_cache(tmp_path, capsys):
    root = fixture_rows("closed")[0]
    runner, _ = fixed_runner(fail=("list", "ready"), show=[root])
    queues.main(phase_file(tmp_path), repo_root=tmp_path, now=NOW, **inject(runner))
    assert "phase bj is closed (closed 2026-10-19T11:30:00Z)" in capsys.readouterr().out


def test_every_table_row_aligns(tmp_path, capsys):
    # Coordinator: the label column is as wide as the longest label, so every count sits in one column.
    runner, _ = fixed_runner()
    queues.main(args(), repo_root=tmp_path, now=NOW, **inject(runner))
    out = capsys.readouterr().out.splitlines()
    start = out.index("") + 1
    table = out[start : start + 1 + len(queues.QUEUES)]
    assert len({re.match(r"^  .*?\s(count|\d+|\?)  ", line).end() for line in table}) == 1  # type: ignore[union-attr]
