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
from atm_bd import phase as config
from atm_bd import queues
from atm_bd.collectors import Failure, Result
from atm_bd.command import CommandFailed, Err, Ok, Output, Timeout

NOW = datetime(2026, 10, 19, 12, 0, tzinfo=UTC)
ROOT = "atm-phase-bj"
REAL_CALLER = config.phase_caller
READY = {"dev-ready", "plan-review", "qa-ready", "fix-ready", "finding-minor", "finding-important", "other-ready"}


@pytest.fixture(autouse=True)
def phase_caller(monkeypatch):
    """Fixture repositories have no phase file; the caller tests below read a real one."""
    monkeypatch.setattr(config, "phase_caller", lambda root, phase: config.Caller("phase-team", "phase-lead"))


HOST = {"load": 1.0, "cores": 8, "load_pct": 12, "disks": []}
HOST_LINE = "host: load 1.0 on 8 cores (12%)"


@pytest.fixture(autouse=True)
def fixed_host(monkeypatch):
    """The host collector reads this machine in-process; tests give it fixed values."""
    monkeypatch.setattr(queues.host, "collect", lambda paths: Result(HOST))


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
    open_rows = fixture_rows()
    ready_rows = [row for row in open_rows if row["id"] in READY]
    task_rows = [task("dev-flight"), task("dev-stalled", reminders=3), task("dev-closed")]
    closed_rows = [bead("dev-closed", "dev", status="closed", closed_at="2026-10-19T11:30:00Z")]
    calls = []

    def run(argv, fix, *, cwd=None, env=None, **kwargs):
        calls.append((list(argv), cwd))
        if argv[0] == "git":
            # Git runs on every queues run (owner: "start w/ git query of branches 'based' on specified integration
            # branch"); this fixed reply is an open trunk with no layers: an empty stack.
            if argv[1] == "rev-parse":
                return Ok(Output(0, "T\nB\n"))
            return Ok(Output(1 if argv[1] == "merge-base" else 0, ""))
        if seen is not None:
            seen.append((argv[0], env))
        if argv[:4] == ["bd", "--readonly", "list", "--all"]:
            rows = open_rows + closed_rows  # list --all: closed beads come in the same read
        elif argv[:3] == ["bd", "--readonly", "ready"]:
            rows = ready_rows
        elif argv[:3] == ["bd", "--readonly", "show"]:
            rows = [open_rows[0]]
        elif argv[:4] == ["atm", "task", "list", "--all"]:
            rows = task_rows
        elif argv[:3] == ["atm", "cron", "list"]:
            rows = []  # the atm collector reads cron state; no schedules: "cron stopped"
        else:
            raise AssertionError(f"unexpected source command: {argv}")
        return Ok(Output(0, json.dumps(rows)))

    return run, calls


def report():
    runner, calls = fixed_runner()
    args = SimpleNamespace(phase=None, root=ROOT, stack=False, timeout=30)
    return queues.build(args, Path("/fixture/product"), now=NOW, runner=runner), calls


@pytest.mark.records("REQ-ABD-0097")
def test_build_classifies_each_queue_from_fixed_json_and_uses_one_bd_collect():
    result, calls = report()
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
    assert ["git", "rev-parse", "integrate/phase-bj", "origin/develop"] in [argv for argv, _ in calls]
    # The bd reads run in parallel: compared as a set, never in order.
    assert sorted(argv for argv, _ in calls if argv[0] == "bd") == [
        ["bd", "--readonly", "list", "--all", *scoped],
        ["bd", "--readonly", "ready", *scoped],
        ["bd", "--readonly", "show", ROOT, "--json"],
    ]
    assert [argv for argv, _ in calls if argv[0] == "atm"] == [
        ["atm", "task", "list", "--all", "--json", "--team", "phase-team", "--as", "phase-lead"],
        ["atm", "cron", "list", "--phase", "bj", "--json"],
        ["atm", "cron", "list", "--phase", "bj-queues", "--json"],
    ]
    assert all(cwd == Path("/fixture/product") for _, cwd in calls)


def test_cron_is_edge_triggered_and_rearms_after_a_row_leaves(tmp_path: Path):
    result, _ = report()
    state = tmp_path / "queues.json"
    first = queues.cron(result, state, 0, now=NOW)
    assert first is not None and {row["id"] for row in first["rows"]} >= {"dev-ready", "fix-ready"}
    assert queues.cron(result, state, 0, now=NOW) is None
    empty = {**result, "queues": {key: [] for key in result["queues"]}}
    assert queues.cron(empty, state, 0, now=NOW) is None
    assert queues.cron(result, state, 0, now=NOW) is not None


def timeout(argv, fix):
    return Err(Timeout("timeout", tuple(argv), 30, fix))


def main_lines(tmp_path, capsys, bd_reply, tasks=None, code=queues.COMPLETE, atm_down=False) -> list[str]:
    base, _ = fixed_runner()

    def run(argv, fix, **kw):
        if argv[0] == "bd" and (reply := bd_reply(argv, fix)) is not None:
            return reply
        if atm_down and argv[0] == "atm":
            return Err(CommandFailed("command_failed", tuple(argv), 1, "daemon refused", fix))
        if tasks is not None and argv[:3] == ["atm", "task", "list"]:
            return Ok(Output(0, json.dumps(tasks)))
        return base(argv, fix, **kw)

    args = SimpleNamespace(
        phase=None, root=ROOT, stack=False, timeout=30, json=False, all=False, min_age=10, state_file=None
    )
    assert queues.main(args, repo_root=tmp_path, runner=run, now=NOW) == code
    return capsys.readouterr().out.splitlines()


def count(lines: list[str], key: str) -> str:
    label = next(label for k, label, _ in queues.QUEUES if k == key)
    return next(line for line in lines if line.startswith(f"  {label:42}")).removeprefix(f"  {label:42}").split()[0]


@pytest.mark.records("REQ-ABD-0095")
def test_bd_down_without_cache_prints_question_marks_and_counts_atm_tasks_by_root_prefix(tmp_path, capsys):
    # Layer 5 (owner): rows None -> "?" for bead-state queues; ATM queues count tasks whose id starts "<root>.".
    tasks = [task(f"{ROOT}.1"), task(f"{ROOT}.2", reminders=3), task("other-phase.1")]
    out = main_lines(tmp_path, capsys, timeout, tasks, queues.PARTIAL)
    assert out[2].startswith(f"root bead {ROOT} not checked in time")
    assert sum(line.startswith("bd read failed: bd --readonly ") for line in out) == 2
    assert (count(out, "in_flight"), count(out, "task_stalled"), count(out, "needs_dev")) == ("1", "1", "?")
    assert not any(line.startswith(("STALE", "ready: computed")) for line in out)


@pytest.mark.records("REQ-ABD-0093")
def test_list_failure_with_cache_prints_stale_line(tmp_path, capsys):
    cache = tmp_path / ".atm-bd" / "bead-queues" / "phase-bj.beads.json"
    cache.parent.mkdir(parents=True)
    cache.write_text(json.dumps({"rows": fixture_rows(), "read_at": "2026-10-19T11:55:00+00:00"}))
    out = main_lines(
        tmp_path, capsys, lambda argv, fix: timeout(argv, fix) if "list" in argv else None, code=queues.PARTIAL
    )
    assert out[4] == "STALE 5m: bead rows as of 2026-10-19T11:55:00+00:00 (bd list failed)"
    assert out[5].startswith("bd read failed: bd --readonly list --all") and count(out, "needs_dev") == "1"


@pytest.mark.records("REQ-ABD-0092")
def test_ready_failure_prints_computed_line(tmp_path, capsys):
    out = main_lines(
        tmp_path, capsys, lambda argv, fix: timeout(argv, fix) if "ready" in argv else None, code=queues.PARTIAL
    )
    assert out[4] == "ready: computed (bd ready timed out or failed)" and out[5].startswith("bd read failed")


def without_root(argv, fix, show):
    if "list" in argv:
        return Ok(Output(0, json.dumps(fixture_rows()[1:])))
    return show(argv, fix) if "show" in argv else None


@pytest.mark.records("REQ-ABD-0096")
def test_missing_root_is_the_first_line_and_the_report_still_prints(tmp_path, capsys):
    # #609: the root problem is a line with its fix; the rest of the report still prints.
    gone = Err(CommandFailed("command_failed", (), 1, f"Issue {ROOT} not found", "x"))
    out = main_lines(tmp_path, capsys, lambda argv, fix: without_root(argv, fix, lambda *_: gone), code=queues.PARTIAL)
    assert out[2] == f"phase bj has no root bead {ROOT}: pour it, or restore it if it was removed"
    assert count(out, "needs_dev") == "1"


@pytest.mark.records("REQ-ABD-0096")
def test_unlabeled_root_names_the_label_command(tmp_path, capsys):
    row = Ok(Output(0, json.dumps([bead(ROOT, "root")])))
    out = main_lines(tmp_path, capsys, lambda argv, fix: without_root(argv, fix, lambda *_: row), code=queues.PARTIAL)
    assert out[2] == f"root bead {ROOT} lacks phase-bj: run bd update {ROOT} --add-label phase-bj"


@pytest.mark.records("REQ-ABD-0098")
def test_closed_phase_prints_closed_title_and_reason_then_the_full_table(tmp_path, capsys):
    # Owner, rule 13: closed phases show the same information (e.g. to check one was not closed prematurely).
    rows = fixture_rows()
    rows[0] |= {"status": "closed", "closed_at": "2026-10-19T11:50:00Z", "close_reason": "done"}
    reply = Ok(Output(0, json.dumps(rows)))
    out = main_lines(tmp_path, capsys, lambda argv, fix: reply if "list" in argv else None)
    assert out[2:5] == ["phase bj is closed (closed 2026-10-19T11:50:00Z)", f"title: {ROOT}", "close reason: done"]
    assert count(out, "needs_dev") == "1"


def test_the_phase_decides_team_and_identity_not_the_callers_env(monkeypatch, tmp_path: Path):
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd" / "phase-bj.toml").write_text('phase-lead = "comps"\nteam = "sc-compose"\n')
    monkeypatch.setattr(config, "phase_caller", REAL_CALLER)
    monkeypatch.setenv("ATM_TEAM", "hermes")
    monkeypatch.setenv("ATM_IDENTITY", "omega-prime")
    monkeypatch.setenv("BEADS_DIR", "/elsewhere")
    seen: list = []
    run, calls = fixed_runner(seen)
    queues.build(SimpleNamespace(phase=None, root=ROOT, stack=False, timeout=30), tmp_path, now=NOW, runner=run)
    atm_calls = [argv for argv, _ in calls if argv[0] == "atm"]
    assert atm_calls[0] == ["atm", "task", "list", "--all", "--json", "--team", "sc-compose", "--as", "comps"]
    assert all("BEADS_DIR" not in env for _, env in seen)
    atm_env = next(env for program, env in seen if program == "atm")
    assert (atm_env["ATM_TEAM"], atm_env["ATM_IDENTITY"]) == ("sc-compose", "comps")


@pytest.mark.records("REQ-ABD-0095")
def test_atm_failure_keeps_every_bead_queue_and_prints_the_atm_line(capsys, tmp_path: Path):
    # #609, owner: "the 'atm-bd queues' is required to always return an actionable result."
    base, _ = fixed_runner()

    def run(argv, fix, **kw):
        if argv[0] == "atm":
            return Err(CommandFailed("command_failed", tuple(argv), 1, "daemon refused", fix))
        return base(argv, fix, **kw)

    args = SimpleNamespace(
        phase=None, root=ROOT, stack=False, timeout=30, json=False, all=False, min_age=10, state_file=None
    )
    assert queues.main(args, repo_root=tmp_path, runner=run, now=NOW) == queues.PARTIAL
    out = capsys.readouterr().out.splitlines()
    assert out[3].startswith("atm read failed: atm task list") and "daemon refused; run atm doctor" in out[3]
    assert all(any(line.startswith(f"  {label:42}") for line in out) for _, label, _ in queues.QUEUES)
    assert "== Dev ready -> needs dispatch (1)" in out and "== In flight (ATM task open) (1)" not in out


def git_runner(replies: dict[str, Output | Err]):
    """A fake runner: git subcommand -> fixed reply; bd/atm reads come from fixed_runner."""
    base, calls = fixed_runner()

    def run(argv, fix, *, cwd=None, env=None, **kwargs):
        if argv[0] == "git":
            calls.append((list(argv), cwd))
            return replies.get(argv[1], Ok(Output(0, "")))
        return base(argv, fix, cwd=cwd, env=env, **kwargs)

    return run, calls


def build_with(replies):
    runner, calls = git_runner(replies)
    return queues.build(
        SimpleNamespace(phase=None, root=ROOT, stack=False, timeout=30),
        Path("/fixture/product"),
        now=NOW,
        runner=runner,
    ), calls


def test_git_issue_is_one_stack_incoherent_row_per_issue():
    # Owner: "start w/ git query of branches 'based' on specified integration branch" - git, not gh stack view.
    refs = "refs/heads/a\tA\t\t\nrefs/remotes/origin/a\tA\t\t\nrefs/heads/b\tB\t\t\n"
    result, _ = build_with(
        {
            "rev-parse": Ok(Output(0, "T\nD\n")),
            "merge-base": Ok(Output(1, "")),
            "for-each-ref": Ok(Output(0, refs)),
            "worktree": Ok(Output(0, "")),
        }
    )
    rows = result["queues"]["stack_incoherent"]
    assert [(row["id"], row["detail"]) for row in rows] == [("stack:integrate/phase-bj:1", "b not pushed")]
    assert result["stack"] == "0 layers on integrate/phase-bj (open, git) · 0 merged · 1 issue"


@pytest.mark.records("REQ-ABD-0095")
def test_git_failure_is_the_stack_line_with_its_fix_and_no_row():
    # #609: always an actionable result.
    failed = Err(CommandFailed("command_failed", ("git", "rev-parse"), 128, "fatal: bad revision", "fetch origin"))
    result, _ = build_with({"rev-parse": failed})
    assert result["queues"]["stack_incoherent"] == []
    assert result["stack"] == "git read failed: git rev-parse: fatal: bad revision; fetch origin"


def test_start_comes_from_root_base_metadata():
    # Item 3 ruling: start = root metadata "base", else base_commit on a <root>.end-* row.
    runner, calls = git_runner(
        {"rev-parse": Ok(Output(0, "T\nD\n")), "merge-base": Ok(Output(0, "")), "rev-list": Ok(Output(0, "L\n"))}
    )

    def run(argv, fix, **kw):
        out = runner(argv, fix, **kw)
        if argv[:4] == ["bd", "--readonly", "list", "--all"]:
            rows = json.loads(out.value.stdout)
            rows.append(bead(f"{ROOT}.end-1", "phase-end", parent=ROOT, metadata={"base_commit": "S0"}))
            return Ok(Output(0, json.dumps(rows)))
        return out

    queues.build(SimpleNamespace(phase=None, root=ROOT, stack=False, timeout=30), Path("/x"), now=NOW, runner=run)
    assert ["git", "rev-list", "--first-parent", "S0..T"] in [argv for argv, _ in calls]


@pytest.mark.records("REQ-ABD-0100")
def test_cached_start_runs_git_without_waiting_for_bd(tmp_path):
    # Owner 12-20 ("Isn't this in cache after first run"): with a cache file git takes the cached start S0, never the
    # start B1 in bd's fresh rows, so git does not depend on (or wait for) bd's answer.
    cache = tmp_path / ".atm-bd" / "bead-queues" / "phase-bj.beads.json"
    cache.parent.mkdir(parents=True)
    cached_rows = [bead(ROOT, "root", metadata={"integration_branch": "integrate/phase-bj", "base": "S0"})]
    cache.write_text(json.dumps({"rows": cached_rows, "read_at": "earlier"}), encoding="utf-8")
    runner, calls = git_runner({"rev-parse": Ok(Output(0, "T\nD\n")), "rev-list": Ok(Output(0, "L\n"))})

    def run(argv, fix, **kw):
        out = runner(argv, fix, **kw)
        if argv[:4] == ["bd", "--readonly", "list", "--all"]:
            rows = json.loads(out.value.stdout)
            rows[0]["metadata"]["base"] = "B1"
            return Ok(Output(0, json.dumps(rows)))
        return out

    queues.build(SimpleNamespace(phase=None, root=ROOT, stack=False, timeout=30), tmp_path, now=NOW, runner=run)
    revs = [argv[-1] for argv, _ in calls if argv[:2] == ["git", "rev-list"]]
    assert "S0..T" in revs and not any(rev.startswith("B1..") for rev in revs)


@pytest.mark.records("REQ-ABD-0100")
def test_no_cache_git_takes_the_start_from_bds_rows(tmp_path):
    # Owner 12-20: git waits for bd's rows only when no cache file exists; the start then comes from those rows.
    runner, calls = git_runner({"rev-parse": Ok(Output(0, "T\nD\n")), "rev-list": Ok(Output(0, "L\n"))})

    def run(argv, fix, **kw):
        out = runner(argv, fix, **kw)
        if argv[:4] == ["bd", "--readonly", "list", "--all"]:
            rows = json.loads(out.value.stdout)
            rows[0]["metadata"]["base"] = "B1"
            return Ok(Output(0, json.dumps(rows)))
        return out

    queues.build(SimpleNamespace(phase=None, root=ROOT, stack=False, timeout=30), tmp_path, now=NOW, runner=run)
    assert ["git", "rev-list", "--first-parent", "B1..T"] in [argv for argv, _ in calls]


def stack_main(capsys, tmp_path, stack, gh_reply, code=queues.COMPLETE):
    """main() with an origin on github.com and one open layer b; gh api answers gh_reply."""
    refs = "refs/heads/b\tB\t\t\nrefs/remotes/origin/b\tB\t\t\n"
    runner, calls = git_runner(
        {
            "rev-parse": Ok(Output(0, "T\nD\n")),
            "merge-base": Ok(Output(1, "")),
            "for-each-ref": Ok(Output(0, refs)),
            "remote": Ok(Output(0, "git@github.com:o/r.git\n")),
        }
    )

    def run(argv, fix, **kw):
        if argv[0] == "gh":
            calls.append((list(argv), None))
            return gh_reply
        if argv[:2] == ["git", "merge-base"] and argv[-2:] == ["T", "B"]:
            return Ok(Output(0, ""))  # b contains the trunk: one layer
        return runner(argv, fix, **kw)

    args = SimpleNamespace(
        phase=None, root=ROOT, stack=stack, timeout=30, json=False, all=False, min_age=10, state_file=None
    )
    assert queues.main(args, repo_root=tmp_path, runner=run, now=NOW) == code
    return capsys.readouterr().out.splitlines(), [argv for argv, _ in calls]


GH_PULLS = Ok(
    Output(
        0, json.dumps([{"head": {"ref": "b"}, "base": {"ref": "integrate/phase-bj"}, "number": 7, "html_url": "u/7"}])
    )
)


@pytest.mark.records("REQ-ABD-0098")
def test_host_line_on_every_run(tmp_path, capsys):
    # Owner: a host line on every run, each alert under it.
    assert main_lines(tmp_path, capsys, lambda argv, fix: None)[1] == HOST_LINE


@pytest.mark.records("REQ-ABD-0095")
def test_host_failure_is_a_line_under_the_host_line_and_the_report_still_prints(monkeypatch, tmp_path, capsys):
    # #609: a host failure prints "host read failed: <error>; <fix>" and nothing stops.
    failed = Result(HOST, Failure("host", "/x: denied", "check that /x exists and is readable"))
    monkeypatch.setattr(queues.host, "collect", lambda paths: failed)
    out = main_lines(tmp_path, capsys, lambda argv, fix: None, code=queues.PARTIAL)
    assert out[1:3] == [HOST_LINE, "host read failed: /x: denied; check that /x exists and is readable"]
    assert out[3].startswith("stack: ") and count(out, "needs_dev") == "1"


def test_stack_runs_github_and_prints_its_line_after_the_stack_line(tmp_path, capsys):
    # Owner: --stack stays; it selects the github collector.
    out, argvs = stack_main(capsys, tmp_path, True, GH_PULLS)
    assert ["gh", "api", "--paginate", "repos/o/r/pulls?state=open&per_page=100"] in argvs
    at = next(i for i, line in enumerate(out) if line.startswith("stack: "))
    assert out[at + 1 : at + 3] == ["github: 1 PRs · 0 issues", "  #7 b -> integrate/phase-bj"]


def test_without_stack_no_gh_call(tmp_path, capsys):
    # Owner: --stack selects the github collector; without it github is not called.
    out, argvs = stack_main(capsys, tmp_path, False, GH_PULLS)
    assert not any(argv[0] == "gh" for argv in argvs) and not any(line.startswith("github") for line in out)


@pytest.mark.records("REQ-ABD-0095")
def test_one_failing_collector_leaves_the_others_output(tmp_path, capsys):
    # #609: collectors run in parallel; one failure never hides the others.
    gh_down = Err(CommandFailed("command_failed", ("gh",), 4, "gh auth login required", "f"))
    out, _ = stack_main(capsys, tmp_path, True, gh_down, queues.PARTIAL)
    assert "github read failed: gh api: gh auth login required; run gh auth login, then rerun" in out
    assert out[1] == HOST_LINE and any(line.startswith("stack: 1 layers") for line in out)
    assert any(line.startswith("atm: ") for line in out) and count(out, "needs_dev") == "1"


@pytest.mark.records("REQ-ABD-0095")
def test_exit_complete_when_every_collector_reads(tmp_path, capsys):
    # Owner, phase m: exit 0 = complete.
    main_lines(tmp_path, capsys, lambda argv, fix: None, code=queues.COMPLETE)


@pytest.mark.records("REQ-ABD-0095")
def test_exit_nothing_usable_when_bd_has_no_rows_and_atm_failed(tmp_path, capsys):
    # Owner, phase m: exit 2 = nothing usable (bd rows None AND atm failed); the report still prints.
    out = main_lines(tmp_path, capsys, timeout, code=queues.FAILED, atm_down=True)
    assert any(line.startswith("atm read failed: ") for line in out)


@pytest.mark.records("REQ-ABD-0095")
def test_exit_partial_on_git_failure(tmp_path, capsys):
    # Owner, phase m: exit 3 = partial on any collector failure, here git.
    base, _ = fixed_runner()

    def run(argv, fix, **kw):
        if argv[0] == "git":
            return Err(CommandFailed("command_failed", tuple(argv), 128, "not a git repository", fix))
        return base(argv, fix, **kw)

    args = SimpleNamespace(
        phase=None, root=ROOT, stack=False, timeout=30, json=True, all=False, min_age=10, state_file=None
    )
    assert queues.main(args, repo_root=tmp_path, runner=run, now=NOW) == queues.PARTIAL


@pytest.mark.records("REQ-ABD-0100")
def test_queues_starts_independent_readers_concurrently(tmp_path):
    from threading import Barrier

    cache = tmp_path / ".atm-bd" / "bead-queues" / "phase-bj.beads.json"
    cache.parent.mkdir(parents=True)
    cache.write_text(json.dumps({"rows": fixture_rows(), "read_at": "2026-10-19T12:00:00+00:00"}))
    base, _ = fixed_runner()
    started = Barrier(3)

    def runner(argv, fix, **kwargs):
        if argv[:4] in (["bd", "--readonly", "list", "--all"], ["atm", "task", "list", "--all"]) or argv[:2] == [
            "git",
            "rev-parse",
        ]:
            started.wait()
        return base(argv, fix, **kwargs)

    result = queues.build(
        SimpleNamespace(phase=None, root=ROOT, stack=False, timeout=30), tmp_path, now=NOW, runner=runner
    )
    assert result["exit"] == queues.COMPLETE


@pytest.mark.records("REQ-ABD-0092")
def test_not_ready_uses_shared_blockers_including_conditional_edges(tmp_path):
    base, _ = fixed_runner()

    def runner(argv, fix, **kwargs):
        result = base(argv, fix, **kwargs)
        if argv[:4] == ["bd", "--readonly", "list", "--all"]:
            rows = json.loads(result.value.stdout)
            target = next(row for row in rows if row["id"] == "blocked")
            target["dependencies"][0]["type"] = "conditional-blocks"
            return Ok(Output(0, json.dumps(rows)))
        return result

    result = queues.build(
        SimpleNamespace(phase=None, root=ROOT, stack=False, timeout=30), tmp_path, now=NOW, runner=runner
    )
    blocked = next(row for row in result["queues"]["not_ready"] if row["id"] == "blocked")
    assert blocked["detail"] == "blocked by prereq"


@pytest.mark.records("REQ-ABD-0092")
@pytest.mark.parametrize("cleared,ready", [([], False), (["outside"], True)])
def test_queues_computed_readiness_uses_cached_outside_clearance(tmp_path, cleared, ready):
    cache = tmp_path / ".atm-bd" / "bead-queues" / "phase-bj.beads.json"
    cache.parent.mkdir(parents=True)
    cache.write_text(json.dumps({"rows": fixture_rows(), "cleared": cleared, "read_at": "2026-10-19T12:00:00+00:00"}))
    base, _ = fixed_runner()

    def runner(argv, fix, **kw):
        if argv[:3] == ["bd", "--readonly", "ready"]:
            return Err(Timeout("timeout", tuple(argv), 30, fix))
        result = base(argv, fix, **kw)
        if argv[:4] == ["bd", "--readonly", "list", "--all"]:
            rows = json.loads(result.value.stdout)
            rows.append(
                bead(
                    "external-dependent",
                    "dev",
                    parent=ROOT,
                    dependencies=[{"issue_id": "external-dependent", "depends_on_id": "outside", "type": "blocks"}],
                )
            )
            return Ok(Output(0, json.dumps(rows)))
        return result

    report = queues.build(
        SimpleNamespace(phase=None, root=ROOT, stack=False, timeout=30), tmp_path, now=NOW, runner=runner
    )
    assert any(row["id"] == "external-dependent" for row in report["queues"]["needs_dev"]) is ready
    if not ready:
        row = next(row for row in report["queues"]["not_ready"] if row["id"] == "external-dependent")
        assert row["detail"] == "blocked by outside"
