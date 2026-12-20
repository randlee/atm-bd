"""atm-bd queues over controlled collector inputs: classification, unread sources, root states, exit codes, --json."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

from atm_bd.collectors import Result
from atm_bd.orchestration import queues
from atm_bd.orchestration.command import Output

NOW = datetime(2026, 10, 19, 12, 0, tzinfo=UTC)
ROOT = "atm-phase-bj"
READY = {f"{ROOT}.{name}" for name in ("dev-ready", "plan-review", "qa-ready", "fix-ready", "finding-minor")}
READY |= {f"{ROOT}.{name}" for name in ("finding-important", "other-ready")}
HOST = Result("host", {"load": 1.0, "cores": 4, "load_pct": 25, "disks": []})


def bead(name: str, stage: str, *, status: str = "open", **extra):
    ident = name if name == ROOT else f"{ROOT}.{name}"
    stamp = "2026-10-19T11:00:00Z"
    parent = None if name == ROOT else ROOT
    row = {"id": ident, "title": name, "status": status, "labels": [f"stage:{stage}"], "parent": parent}
    return row | {"priority": 2, "created_at": stamp, "updated_at": stamp, **extra}


def rows():
    return [
        bead(ROOT, "root"),
        bead("sprint-done", "sprint"),
        bead("sprint-done.1", "dev", status="closed", parent=f"{ROOT}.sprint-done"),
        bead("dev-flight", "dev"),
        bead("dev-stalled", "dev"),
        bead("dev-closed", "dev", status="closed", closed_at="2026-10-19T11:30:00Z"),
        bead("dev-ready", "dev", metadata={"difficulty": "hard"}),
        bead("plan-review", "plan-review"),
        bead("qa-ready", "qa"),
        bead("fix-ready", "fix", metadata={"finding_ref": "F-9", "round": 2, "filed_by": "qa"}),
        bead("finding-minor", "finding", metadata={"severity": "minor", "reviewer": "qa"}),
        bead("finding-important", "finding", metadata={"severity": "important", "reviewer": "qa"}),
        bead("other-ready", "other"),
        bead("claimed", "dev", status="in_progress", started_at="2026-10-19T10:00:00Z"),
        bead("blocked", "dev"),
    ]


def task(name: str, *, reminders: int = 0):
    ident = f"{ROOT}.{name}"
    return {
        "task_id": ident,
        "assignee": "dev",
        "state": "active",
        "reminder_count": reminders,
        "assigned_at": "2026-10-19T10:00:00Z",
    }


TASKS = [task("dev-flight"), task("dev-stalled", reminders=3), task("dev-closed"), {"task_id": "other.1"}]


def ids(queue):
    return [row["id"].removeprefix(f"{ROOT}.") for row in queue]


def test_classify_puts_each_bead_in_its_queue_from_bd_readiness():
    q = queues.classify(rows(), READY, TASKS, ROOT, NOW)
    expected = {
        "in_flight": ["dev-flight"],
        "task_stalled": ["dev-stalled"],
        "task_bead_closed": ["dev-closed"],
        "claimed_no_task": ["claimed"],
        "container_closable": ["sprint-done"],
        "needs_plan_review": ["plan-review"],
        "needs_dev": ["dev-ready"],
        "needs_qa": ["qa-ready"],
        "needs_fix": ["fix-ready"],
        "minor_backlog": ["finding-minor"],
        "needs_finding_fix": ["finding-important"],
        "ready_other": ["other-ready"],
        "not_ready": ["blocked"],
        "stack_incoherent": [],
    }
    assert {key: ids(value) for key, value in q.items()} == expected


def test_without_rows_only_atm_queues_count_and_the_rest_are_unknown():
    q = queues.classify(None, set(), TASKS, ROOT, NOW)
    assert ids(q["in_flight"]) == ["dev-closed", "dev-flight"] and ids(q["task_stalled"]) == ["dev-stalled"]
    assert all(q[key] is None for key in q if key not in {"in_flight", "task_stalled", "stack_incoherent"})


def test_without_atm_the_task_queues_are_unknown():
    q = queues.classify(rows(), READY, None, ROOT, NOW)
    assert all(q[key] is None for key in queues.NEEDS_ATM)
    assert ids(q["needs_dev"]) == ["dev-ready"]


def phase_repo(tmp_path: Path, branch: str = 'integration_branch = "integrate/phase-bj"\n') -> Path:
    (tmp_path / ".atm-bd").mkdir()
    text = f'root = "{ROOT}"\nphase-lead = "comps"\nteam = "sc-compose"\n{branch}'
    (tmp_path / ".atm-bd" / "phase-bj.toml").write_text(text)
    return tmp_path


def runner(listed=None, ready=None, tasks=None, show=None, seen=None):
    """None means that source times out; git always fails (stack tests live with the git collector)."""

    def run(argv, *, env=None, timeout_s=20, **_):
        if seen is not None:
            seen.append((list(argv), env))
        value = {"list": listed, "ready": ready, "show": show}.get(argv[2]) if argv[0] == "bd" else None
        if argv[:3] == ["atm", "task", "list"]:
            value = tasks
        elif argv[:3] == ["atm", "cron", "list"]:
            value = []
        elif argv[0] == "git":
            return Output(128, "", "fatal: not a git repository")
        if value is None:
            return Output(None, "", f"timed out after {timeout_s}s")
        return Output(0, json.dumps(value))

    return run


def main(repo: Path, run, capsys, **flags):
    args = SimpleNamespace(**{"phase": "bj", "all": False, "json": False, "min_age": 0, "state_file": None} | flags)
    args.timeout = 3
    code = queues.main(args, repo_root=repo, runner=run, now=NOW, collect_host=lambda paths: HOST)
    return code, capsys.readouterr().out


def test_ready_timeout_computes_readiness_and_exits_partial(tmp_path, capsys):
    code, out = main(phase_repo(tmp_path), runner(rows(), None, TASKS), capsys)
    lines = out.splitlines()
    assert code == 3 and lines[1] == "ready: computed (bd ready timed out)"
    assert lines[2].startswith("host: load 1.0") and lines[3].startswith("  ! bd: bd --readonly ready")
    assert any(line.startswith("  ! git: git rev-parse") for line in lines) and "stack: ? (git unavailable)" in out


def test_list_timeout_uses_cache_and_says_stale(tmp_path, capsys):
    repo = phase_repo(tmp_path)
    main(repo, runner(rows(), [{"id": i} for i in sorted(READY)], TASKS), capsys)
    code, out = main(repo, runner(None, [{"id": i} for i in sorted(READY)], TASKS), capsys)
    assert code == 3 and out.splitlines()[1] == "STALE: rows as of 2026-10-19T12:00:00+00:00"
    assert "  Dev ready -> needs dispatch" in out and "ready: computed" not in out


def test_both_bd_reads_fail_with_no_cache_shows_unknown_and_atm_queues(tmp_path, capsys):
    code, out = main(phase_repo(tmp_path), runner(None, None, TASKS), capsys)
    table = {
        line[2:54].strip(): line[54:61].strip() for line in out.splitlines() if line.startswith("  ") and len(line) > 60
    }
    assert code == 3 and table["Dev ready -> needs dispatch"] == "?" and table["In flight (ATM task open)"] == "2"


def test_bd_and_atm_both_down_is_nothing_usable(tmp_path, capsys):
    code, out = main(phase_repo(tmp_path), runner(None, None, None), capsys)
    assert code == 2 and out.splitlines()[1].startswith("host:") and "  ! atm: atm task list" in out


def test_closed_phase_shows_the_same_table_under_its_close_facts(tmp_path, capsys):
    closed = [r | {"status": "closed", "closed_at": "2026-10-19T11:00:00Z"} for r in rows()]
    closed[0] |= {"close_reason": "phase-end report published"}
    code, out = main(phase_repo(tmp_path), runner(closed, [], []), capsys)
    lines = out.splitlines()
    assert lines[1:4] == [
        "phase bj is closed (closed 2026-10-19T11:00:00Z)",
        f"title: {ROOT}",
        "close reason: phase-end report published",
    ]
    assert "  Dev ready -> needs dispatch" in out and code == 3  # git fails in this fixture


def test_missing_and_unlabeled_roots_name_their_fix(tmp_path, capsys):
    repo = phase_repo(tmp_path)
    code, out = main(repo, runner(rows()[1:], [], [], show=[]), capsys)
    assert code == 2 and out.splitlines()[1] == (
        f"phase bj has no root bead {ROOT}: pour it, or restore it if it was removed"
    )
    code, out = main(repo, runner(rows()[1:], [], [], show=[{"id": ROOT}]), capsys)
    assert code == 2 and f"bd update {ROOT} --add-label phase-bj" in out


def test_json_reports_unavailable_and_an_unread_queue_keeps_its_rows(tmp_path, capsys):
    repo = phase_repo(tmp_path)
    code, out = main(repo, runner(rows(), [{"id": i} for i in sorted(READY)], TASKS), capsys, json=True)
    first = json.loads(out)
    assert code == 3 and [f["source"] for f in first["unavailable"]] == ["git"]
    assert "dev-ready" in ids(first["rows"])
    code, out = main(repo, runner(rows(), [{"id": i} for i in sorted(READY)], None), capsys, json=True)
    second = json.loads(out)
    assert second["rows"] == [] and {f["source"] for f in second["unavailable"]} == {"atm", "git"}
    state = json.loads((repo / ".atm-bd" / "bead-queues" / f"{ROOT}.json").read_text())
    assert f"task_stalled:{ROOT}.dev-stalled" in state["reported"]  # atm unread: its rows are not dropped


def test_the_phase_decides_team_and_identity_not_the_callers_env(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("ATM_TEAM", "hermes")
    monkeypatch.setenv("ATM_IDENTITY", "omega-prime")
    monkeypatch.setenv("BEADS_DIR", "/elsewhere")
    seen: list = []
    main(phase_repo(tmp_path), runner(rows(), [], TASKS, seen=seen), capsys)
    atm = next((argv, env) for argv, env in seen if argv[:3] == ["atm", "task", "list"])
    assert atm[0][-4:] == ["--team", "sc-compose", "--as", "comps"]
    assert (atm[1]["ATM_TEAM"], atm[1]["ATM_IDENTITY"]) == ("sc-compose", "comps")
    assert all("BEADS_DIR" not in env for argv, env in seen if argv[0] == "bd")
    assert any(argv[:6] == ["bd", "--readonly", "list", "--all", "-l", "phase-bj"] for argv, _ in seen)


def test_no_time_left_for_the_root_check_names_both_causes_and_fixes(tmp_path, capsys):
    repo = phase_repo(tmp_path)
    main(repo, runner([*rows()], [], []), capsys)  # writes the cache file
    clock = iter([100.0, 100.0, 104.0]).__next__  # build, bd's parallel calls, then the show: past the deadline
    args = SimpleNamespace(phase="bj", all=False, json=False, min_age=0, state_file=None, timeout=3)
    code = queues.main(
        args, repo_root=repo, runner=runner(rows()[1:], [], []), now=NOW, collect_host=lambda p: HOST, clock=clock
    )
    out = capsys.readouterr().out.splitlines()
    assert code == 2 and out[1].startswith(f"root {ROOT} is not in the phase-bj rows and no time remained")
    assert "pour it" in out[1] and f"bd update {ROOT} --add-label phase-bj" in out[1]
