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
        tree = ast.parse((repo / name).read_text(), filename=name)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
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
    from atm_bd.bd import list_beads_by_id, list_children, list_phase_beads

    assert list_phase_beads("p", lambda args: args) == [
        "--readonly",
        "list",
        "-l",
        "phase-p",
        "--exclude-label",
        "anchor",
        "-n",
        "0",
        "--json",
    ]
    assert "--all" in list_phase_beads("p", lambda args: args, include_closed=True)
    assert list_children("root", lambda args: args)[2] == "root"
    assert list_beads_by_id(["a", "b"], lambda args: args)[2] == "a,b"


def test_batched_history_is_id_scoped_and_supplies_fallbacks():
    from atm_bd.bd import apply_status_history, blocked_hours, status_history

    args = status_history(["task", "a'b"], lambda query: query)
    assert args[0] == "sql"
    assert "where id in ('task','a''b')" in args[1]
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
    phase_report.collect(tmp_path, "team", "p", "root")
    assert sum(args[:2] == ("bd", "sql") for args in calls) == 1
    assert not any(args[:2] == ("bd", "history") for args in calls)
