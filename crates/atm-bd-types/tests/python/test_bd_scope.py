"""Enforce one implementation of scoped bead lists."""

import ast
import subprocess
from pathlib import Path


def test_no_bd_lists_outside_shared_module():
    repo = Path(__file__).resolve().parents[4]
    names = subprocess.check_output(["git", "ls-files", "crates/**/*.py", "plugins/**/*.py"], cwd=repo, text=True)
    for name in names.splitlines():
        if any(part in {"test", "tests", "fixtures"} for part in Path(name).parts) or name.endswith("/atm_bd/bd.py"):
            continue
        if not (repo / name).is_file():
            continue
        tree = ast.parse((repo / name).read_text(), filename=name)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "run"
                and isinstance(node.func.value, ast.Call)
            ):
                constructor = node.func.value.func
                if isinstance(constructor, ast.Name) and constructor.id == "Bd":
                    raise AssertionError(f"{name}:{node.lineno}: use a scoped Bd method")
            groups = [node.args] + [a.elts for a in node.args if isinstance(a, (ast.List, ast.Tuple))]
            for args in groups:
                literals = [x.value for x in args if isinstance(x, ast.Constant) and isinstance(x.value, str)]
                if (
                    len(literals) >= 2
                    and literals[0] == "bd"
                    and any(
                        op in literals[1:3]
                        for op in ("list", "show", "ready", "history", "query", "search", "export", "count", "sql")
                    )
                ):
                    raise AssertionError(f"{name}:{node.lineno}: use atm_bd.bd")
                if (
                    isinstance(node.func, ast.Name)
                    and node.func.id == "run_bd"
                    and literals[:1]
                    and literals[0] in ("list", "show", "ready", "history", "query", "search", "export", "count", "sql")
                ):
                    raise AssertionError(f"{name}:{node.lineno}: use atm_bd.bd")


def test_bd_timeout_and_scoped_variants():
    import subprocess

    from atm_bd.bd import Bd

    calls = []

    def run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, "[]", "")

    bd = Bd(runner=run)
    bd.phase("p")
    bd.phase("p", include_closed=True)
    bd.phase("p", include_closed=True, include_anchors=True)
    bd.ids(["a", "b"])
    assert calls[0] == ["bd", "--readonly", "list", "-l", "phase-p", "--exclude-label", "anchor", "-n", "0", "--json"]
    assert "--all" in calls[1]
    assert calls[2] == ["bd", "list", "-l", "phase-p", "--all", "-n", "0", "--json"]
    assert calls[3][3] == "a,b"


def test_history_of_no_ids_runs_no_bd_command():
    from atm_bd.bd import Bd

    calls = []

    def runner(args, **kwargs):
        calls.append(args)
        raise AssertionError(f"unexpected bd command: {args}")

    assert Bd(runner=runner).history([]) == []
    assert calls == []


def test_batched_history_is_id_scoped_and_supplies_fallbacks():
    import subprocess

    from atm_bd.bd import Bd, apply_status_history, blocked_hours

    calls = []

    def runner(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, "[]", "")

    Bd(runner=runner).history(["task", "a'b"])
    assert calls[0][1] == "sql"
    assert "where id in ('task','a''b')" in calls[0][2]
    beads = {"task": {"id": "task", "parent": "sprint"}, "sprint": {"id": "sprint"}}
    apply_status_history(
        beads,
        [
            {
                "id": "task",
                "status": "in_progress",
                "assignee": "dev",
                "f": "2026-01-01T01:00:00",
                "l": "2026-01-01T02:00:00",
            },
            {
                "id": "task",
                "status": "blocked",
                "assignee": "dev",
                "f": "2026-01-01T02:00:00",
                "l": "2026-01-01T04:30:00",
            },
            {"id": "unrelated", "status": "blocked"},
        ],
    )
    assert beads["task"]["started_at"] == "2026-01-01T01:00:00"
    assert beads["task"]["assignee"] == "dev"
    assert blocked_hours(beads, "sprint") == 2.5


def test_phase_report_queries_history_once_for_selected_ids(monkeypatch, tmp_path):
    from atm_bd import phase_report

    beads = {"root": {"id": "root"}, "sprint": {"id": "sprint", "parent": "root"}}
    calls = []
    monkeypatch.setattr(phase_report, "load_beads", lambda *_: beads)
    monkeypatch.setattr(phase_report, "warnings", lambda _: [])

    def read(*args, **kwargs):
        calls.append(args)
        if args[:2] == ("bd", "sql"):
            assert "where id in ('root','sprint')" in args[2]
            return []
        return []

    monkeypatch.setattr(phase_report, "read_json", read)
    from atm_bd.bd import Bd

    monkeypatch.setattr(Bd, "history", lambda self, ids: read("bd", "sql", "where id in ('root','sprint')"))
    phase_report.collect(tmp_path, "team", "p", "root")
    assert sum(args[:2] == ("bd", "sql") for args in calls) == 1
    assert not any(args[:2] == ("bd", "history") for args in calls)


def test_shared_runner_reports_command_and_parse_failures():
    import subprocess

    import pytest
    from atm_bd.bd import Bd, BdError

    for result in (
        subprocess.CompletedProcess([], 1, "", "offline"),
        subprocess.CompletedProcess([], 0, "bad json", ""),
    ):
        with pytest.raises(BdError, match="bd command failed"):
            Bd(runner=lambda *args, result=result, **kwargs: result).phase("p")


def test_plan_beads_use_scoped_shared_reads():
    import subprocess

    from atm_bd.bd import Bd

    calls = []

    def runner(args, **kwargs):
        calls.append(args)
        payload = '[{"id":"child","parent":"parent"}]' if args[1:3] == ["--readonly", "list"] else '[{"id":"parent"}]'
        return subprocess.CompletedProcess(args, 0, payload, "")

    rows = Bd(runner=runner).plan_beads("p")
    assert [row["id"] for row in rows] == ["child", "parent"]
    assert calls[0] == [
        "bd",
        "--readonly",
        "list",
        "-l",
        "phase-p",
        "--exclude-label",
        "anchor",
        "--all",
        "-n",
        "0",
        "--json",
    ]
    assert calls[1][1:4] == ["list", "--id", "parent"]


def test_ids_select_all_statuses_and_preserve_missing():
    import json

    from atm_bd.bd import Bd

    rows = [{"id": "h", "status": "hooked"}, {"id": "p", "status": "pinned"}]

    def runner(args, **kwargs):
        selected = args[args.index("--status") + 1].split(",")
        assert set(selected) == {"open", "in_progress", "hooked", "blocked", "deferred", "pinned", "closed"}
        requested = args[args.index("--id") + 1].split(",")
        result = [row for row in rows if row["id"] in requested and row["status"] in selected]
        return subprocess.CompletedProcess(args, 0, json.dumps(result), "")

    bd = Bd(runner=runner)
    assert bd.ids(["h", "p", "missing"]) == rows
    assert bd.ids(["missing"]) == []
