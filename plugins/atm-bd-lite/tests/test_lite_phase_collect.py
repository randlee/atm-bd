"""Acceptance test for fixture-backed phase collection."""

import json
import os
import subprocess
import sys
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures/phase-report"
COLLECTOR = Path(__file__).parent.parent / "scripts/lite-phase-collect.py"
RENDERER = Path(__file__).parent.parent / "scripts/lite-report-render.sh"


def test_collects_phase_tasks_history_discrepancies_and_warnings(tmp_path):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    bd = bindir / "bd"
    bd.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, pathlib, sys\n"
        "root = pathlib.Path(os.environ['PHASE_FIXTURE'])\n"
        "if 'list' in sys.argv[1:3]: print((root / 'beads.json').read_text())\n"
        "elif sys.argv[1] == 'history': print((root / ('history-' + sys.argv[2] + '.json')).read_text())\n"
    )
    atm = bindir / "atm"
    atm.write_text(
        "#!/usr/bin/env python3\n"
        "import os, pathlib, sys\n"
        "root = pathlib.Path(os.environ['PHASE_FIXTURE'])\n"
        "if sys.argv[1:3] == ['task', 'history']:\n"
        "    limit = int(sys.argv[sys.argv.index('--limit') + 1])\n"
        "    if not 1 <= limit <= 10000: raise SystemExit('task limit must be between 1 and 10000')\n"
        "    print((root / 'tasks.json').read_text())\n"
        "elif sys.argv[1] == 'members': print((root / 'roster.json').read_text())\n"
    )
    bd.chmod(0o755)
    atm.chmod(0o755)
    home = tmp_path / "home"
    (home / ".atm/logs").mkdir(parents=True)
    (home / ".atm/logs/atm.log.jsonl").write_text(
        (FIXTURE / "atm.log.jsonl").read_text()
    )
    output = tmp_path / "out/phase.json"
    env = os.environ.copy()
    env.update(
        {
            "PATH": f"{bindir}{os.pathsep}{env['PATH']}",
            "HOME": str(home),
            "PHASE_FIXTURE": str(FIXTURE),
            "SOURCE_DATE_EPOCH": "1780394400",
        }
    )
    result = subprocess.run(
        [
            sys.executable,
            str(COLLECTOR),
            "--phase",
            "p7",
            "--team",
            "atm-bd",
            "--root",
            "p7",
            "--out",
            str(output),
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    actual = json.loads(output.read_text())
    expected = json.loads((FIXTURE / "expected.json").read_text())
    assert actual == expected
    assert any(
        item["kind"] == "task-closed-bead-open" for item in actual["discrepancies"]
    )
    assert {item["code"] for item in actual["warnings"]} == {"CRON_FAILED"}
    rendered = tmp_path / "rendered"
    page = subprocess.run(
        ["sh", str(RENDERER), str(output), str(rendered)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert page.returncode == 0, page.stderr
    assert {item.name for item in rendered.iterdir()} == {
        "index.html",
        "sprint-p7.sprint-1.html",
        "all-sprints.html",
    }
    index = (rendered / "index.html").read_text()
    detail = (rendered / "sprint-p7.sprint-1.html").read_text()
    assert "task-closed-bead-open" in index and "CRON_FAILED" in index
    assert "Status: closed" in detail and "Outcome: completed" in detail
    checked_in = FIXTURE / "rendered"
    for page in rendered.glob("*.html"):
        assert page.read_text() == (checked_in / page.name).read_text()


def test_closed_containers_do_not_require_task_closes(tmp_path, monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location("lite_phase_collect", COLLECTOR)
    collector = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(collector)
    beads = [
        {"id": "phase", "parent": None, "status": "closed", "labels": ["stage:phase"]},
        {
            "id": "phase.stack",
            "parent": "phase",
            "status": "closed",
            "labels": ["stage:stack"],
        },
        {
            "id": "sprint",
            "parent": "phase",
            "status": "closed",
            "labels": ["stage:sprint"],
        },
        {"id": "dev", "parent": "sprint", "status": "closed", "labels": ["stage:dev"]},
        {"id": "qa", "parent": "sprint", "status": "closed", "labels": ["stage:qa"]},
    ]
    tasks = {
        "tasks": [
            {"task_id": "qa", "assignee": "qa", "closed_at": "2026-01-01T00:00:00Z"}
        ],
        "events": [],
    }

    def read_json(*args):
        if args[:3] == ("bd", "--readonly", "list"):
            return beads
        if args[:2] == ("bd", "sql"):
            return []
        if args[:3] == ("atm", "task", "history"):
            return tasks
        if args[:2] == ("atm", "members"):
            return []
        raise AssertionError(args)

    output = tmp_path / "phase.json"
    monkeypatch.setattr(collector.phase_report, "read_json", read_json)
    monkeypatch.setattr(
        collector.phase_report.Bd, "phase", lambda self, phase, **kwargs: beads
    )
    monkeypatch.setattr(collector.phase_report.Bd, "history", lambda self, ids: [])
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "collector",
            "--phase",
            "p",
            "--team",
            "t",
            "--root",
            "phase",
            "--out",
            str(output),
        ],
    )
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "0")
    collector.main()
    report = json.loads(output.read_text())
    flagged = {
        d["bead_id"]
        for d in report["discrepancies"]
        if d["kind"] == "bead-closed-no-task-close"
    }
    assert flagged == {"dev"}
    assert {s["id"] for s in report["sprints"]} == {"sprint"}


def test_phase_report_template_renders_into_report_worktree(tmp_path):
    template = (RENDERER.parent.parent / "templates/phase-report.xml.j2").read_text()
    assignments = "\n".join(
        line
        for line in template.splitlines()
        if line.startswith(("REPORT_ROOT=", "PHASE_DIR="))
    )
    worktree = tmp_path / "report-worktree"
    worktree.mkdir()
    phase_json = tmp_path / "phase.json"
    phase_json.write_bytes((FIXTURE / "expected.json").read_bytes())
    env = {
        **os.environ,
        "REPORT_WT": str(worktree),
        "REPORT_VERSION": "v1",
        "PROFILE": "lite",
        "PHASE": "p7",
        "PYTHON": sys.executable,
    }
    result = subprocess.run(
        [
            "bash",
            "-c",
            assignments + '\nsh "$1" "$2" "$PHASE_DIR"',
            "_",
            str(RENDERER),
            str(phase_json),
        ],
        cwd=worktree,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert (worktree / "site/reports/v1/lite/phase-p7/index.html").is_file()


def test_report_lists_cancelled_bead_reason(tmp_path):
    data = json.loads((FIXTURE / "expected.json").read_text())
    bead_id, bead = next(iter(data["beads"].items()))
    bead["close_reason"] = "Cancelled: phase no longer needed"
    phase_json = tmp_path / "phase.json"
    phase_json.write_text(json.dumps(data))
    rendered = tmp_path / "rendered"
    result = subprocess.run(
        ["sh", str(RENDERER), str(phase_json), str(rendered)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    page = (rendered / "index.html").read_text()
    assert bead_id in page
    assert "Cancelled: phase no longer needed" in page


def test_report_lists_deferred_bead_reason(tmp_path):
    data = json.loads((FIXTURE / "expected.json").read_text())
    data["deferred"] = [
        {
            "id": "p7.sprint-9",
            "title": "Later sprint",
            "reason": "blocked on upstream release",
        }
    ]
    phase_json = tmp_path / "phase.json"
    phase_json.write_text(json.dumps(data))
    rendered = tmp_path / "rendered"
    result = subprocess.run(
        ["sh", str(RENDERER), str(phase_json), str(rendered)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    page = (rendered / "index.html").read_text()
    assert (
        "<td>p7.sprint-9</td><td>Later sprint</td><td>blocked on upstream release</td>"
        in page
    )
