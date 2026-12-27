"""Enforce one implementation of scoped bead lists."""

import ast
import subprocess
from pathlib import Path

import pytest
from atm_bd.command import CommandFailed, Err, Ok, Output, Timeout


def test_no_bd_lists_outside_shared_module():
    repo = Path(__file__).resolve().parents[2]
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


def test_bd_timeout_and_scoped_variants(tmp_path):

    from atm_bd.bd import Bd

    calls = []

    def run(args, *_, **kwargs):
        calls.append(args)
        return Ok(Output(0, "[]"))

    bd = Bd(tmp_path, runner=run)
    bd.phase("p")
    bd.phase("p", include_closed=True)
    bd.ids(["a", "b"])
    assert calls[0] == ["bd", "--readonly", "list", "-l", "phase-p", "--exclude-label", "anchor", "-n", "0", "--json"]
    assert "--all" in calls[1]
    assert calls[2][3] == "a,b"


def test_batched_history_is_id_scoped_and_supplies_fallbacks():

    from atm_bd.bd import Bd, apply_status_history, blocked_hours

    calls = []

    def runner(args, *_, **kwargs):
        calls.append(args)
        return Ok(Output(0, "[]"))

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

    import pytest
    from atm_bd.bd import Bd, BdError

    for result in (Err(CommandFailed("command_failed", (), 1, "offline", "")), Ok(Output(0, "bad json"))):
        with pytest.raises(BdError, match="bd command failed"):
            Bd(runner=lambda *args, result=result, **kwargs: result).phase("p")


def test_plan_beads_use_scoped_shared_reads():

    from atm_bd.bd import Bd

    calls = []

    def runner(args, *_, **kwargs):
        calls.append(args)
        payload = '[{"id":"child","parent":"parent"}]' if args[1:3] == ["--readonly", "list"] else '[{"id":"parent"}]'
        return Ok(Output(0, payload))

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

    def runner(args, *_, **kwargs):
        selected = args[args.index("--status") + 1].split(",")
        assert set(selected) == {"open", "in_progress", "hooked", "blocked", "deferred", "pinned", "closed"}
        requested = args[args.index("--id") + 1].split(",")
        result = [row for row in rows if row["id"] in requested and row["status"] in selected]
        return Ok(Output(0, json.dumps(result)))

    bd = Bd(runner=runner)
    assert bd.ids(["h", "p", "missing"]) == rows
    assert bd.ids(["missing"]) == []


@pytest.mark.records("REQ-ABD-0097")
def test_automated_bd_reads_use_collector():

    root = Path(__file__).resolve().parents[2] / "python"
    allow = {
        "atm_bd/collectors/bd.py",
        "atm_bd/bd.py",
        "atm_bd/cli.py",
        "atm_bd/profile.py",
        "atm_bd/phase_report.py",
        "atm_bd_lite/__init__.py",
    }
    reads = {
        "phase",
        "show",
        "list",
        "ready",
        "history",
        "plan_beads",
        "ids",
        "query",
        "search",
        "sql",
        "export",
        "count",
    }
    violations = []
    for path in root.rglob("*.py"):
        name = path.relative_to(root).as_posix()
        if name in allow:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=name)
        aliases = {"Bd"}
        aliases.update(
            alias.asname or alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
            for alias in node.names
            if alias.name == "Bd"
        )
        instances = {
            target.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Assign)
            and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Name)
            and node.value.func.id in aliases
            for target in node.targets
            if isinstance(target, ast.Name)
        }
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if isinstance(node.func, ast.Attribute) and node.func.attr in reads | {"run"}:
                owner = node.func.value
                is_bd = (isinstance(owner, ast.Name) and owner.id in instances) or (
                    isinstance(owner, ast.Call) and isinstance(owner.func, ast.Name) and owner.func.id in aliases
                )
                single_show = (
                    name.endswith("/route_owner.py")
                    and node.func.attr == "show"
                    and any(
                        isinstance(parent, ast.If)
                        and ast.unparse(parent.test) == "len(ids) > 1"
                        and any(node is child for branch in parent.orelse for child in ast.walk(branch))
                        for parent in ast.walk(tree)
                    )
                )
                invoked_read = node.func.attr in reads or any(
                    isinstance(arg, (ast.List, ast.Tuple))
                    and any(isinstance(item, ast.Constant) and item.value in reads for item in arg.elts)
                    for arg in node.args
                )
                if is_bd and invoked_read and not single_show:
                    violations.append(f"{name}:{node.lineno}")
            for arg in node.args:
                if isinstance(arg, (ast.List, ast.Tuple)):
                    words = [
                        item.value
                        for item in arg.elts
                        if isinstance(item, ast.Constant) and isinstance(item.value, str)
                    ]
                    if words[:1] == ["bd"] and any(word in reads for word in words[1:]):
                        violations.append(f"{name}:{node.lineno}")
    assert not violations


@pytest.mark.records("REQ-ABD-0093", "REQ-ABD-0097")
def test_bd_phase_full_list_updates_phase_cache_preserving_clearance(tmp_path):
    import json

    from atm_bd.bd import Bd
    from atm_bd.collectors.bd import cache_path

    path = cache_path(tmp_path, "p")
    assert path == tmp_path / ".atm-bd/bead-queues/phase-p.beads.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"rows": [], "cleared": ["outside"], "read_at": "old"}))
    rows = [{"id": "p", "status": "open"}]
    result = Bd(tmp_path, runner=lambda *a, **k: Ok(Output(0, json.dumps(rows)))).phase("p", include_closed=True)
    cached = json.loads(path.read_text())
    assert result == rows and cached["rows"] == rows and cached["cleared"] == ["outside"]
    assert cached["read_at"] != "old"


@pytest.mark.records("REQ-ABD-0093", "REQ-ABD-0097")
def test_bd_phase_failed_list_keeps_cache_bytes(tmp_path):
    from atm_bd.bd import Bd, BdError
    from atm_bd.collectors.bd import cache_path

    path = cache_path(tmp_path, "p")
    path.parent.mkdir(parents=True)
    before = b'{"rows": [], "cleared": ["outside"], "read_at": "old"}\n'
    path.write_bytes(before)
    with pytest.raises(BdError):
        Bd(tmp_path, runner=lambda *a, **k: Err(Timeout("timeout", ("bd",), 1, "fix"))).phase("p", include_closed=True)
    assert path.read_bytes() == before


@pytest.mark.records("REQ-ABD-0093", "REQ-ABD-0097")
def test_bd_phase_cache_write_failure_does_not_fail_read(tmp_path, monkeypatch):
    import json

    from atm_bd.bd import Bd
    from atm_bd.collectors import Failure, bd

    rows = [{"id": "p"}]
    monkeypatch.setattr(bd, "save", lambda *a, **k: Failure("bd", "cache unavailable", "repair cache"))
    assert Bd(tmp_path, runner=lambda *a, **k: Ok(Output(0, json.dumps(rows)))).phase("p", include_closed=True) == rows
