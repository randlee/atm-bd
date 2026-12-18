"""phase_report: collect() golden phase.json."""

import json
import os
from pathlib import Path

import pytest
from atm_bd import phase_report

REPO = Path(__file__).resolve().parents[4]
FIXTURE = REPO / "plugins/atm-bd-lite/tests/fixtures/phase-report"


def _write_tool(path: Path, body: str) -> None:
    path.write_text(
        "#!/usr/bin/env python3\nimport os, pathlib, sys\nroot = pathlib.Path(os.environ['PHASE_FIXTURE'])\n" + body
    )
    path.chmod(0o755)


@pytest.fixture
def fixture_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    bindir = tmp_path / "bin"
    bindir.mkdir()
    _write_tool(
        bindir / "bd",
        "if 'list' in sys.argv[1:3]: print((root / 'beads.json').read_text())\n"
        "elif sys.argv[1] == 'history': print((root / ('history-' + sys.argv[2] + '.json')).read_text())\n",
    )
    _write_tool(
        bindir / "atm",
        "if sys.argv[1:3] == ['task', 'history']: print((root / 'tasks.json').read_text())\n"
        "elif sys.argv[1] == 'members': print((root / 'roster.json').read_text())\n",
    )
    home = tmp_path / "home"
    (home / ".atm/logs").mkdir(parents=True)
    (home / ".atm/logs/atm.log.jsonl").write_text((FIXTURE / "atm.log.jsonl").read_text())
    monkeypatch.setenv("PATH", f"{bindir}:{os.environ['PATH']}")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PHASE_FIXTURE", str(FIXTURE))
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1780394400")
    return tmp_path


def test_collect_is_byte_identical_to_golden(fixture_env: Path) -> None:
    result = phase_report.collect(fixture_env, "atm-bd", "p7", "p7")
    golden = (FIXTURE / "expected.json").read_bytes()
    assert (json.dumps(result, indent=2) + "\n").encode() == golden


def test_collect_groups_direct_children_by_wave_and_keeps_unlabelled_on_root(
    fixture_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    beads = {
        "phase": {"id": "phase", "status": "open", "labels": ["stage:phase-root"]},
        "phase.dev-1": {"id": "phase.dev-1", "parent": "phase", "status": "closed", "labels": ["stage:dev", "wave:1"]},
        "phase.dev-2": {"id": "phase.dev-2", "parent": "phase", "status": "closed", "labels": ["stage:dev", "wave:2"]},
        "phase.dev-unwaved": {
            "id": "phase.dev-unwaved",
            "parent": "phase",
            "status": "closed",
            "labels": ["stage:dev"],
        },
    }
    monkeypatch.setattr(phase_report, "load_beads", lambda *_: beads)

    class History:
        def __init__(self, *_args):
            pass

        def history(self, _ids):
            return []

    monkeypatch.setattr(phase_report, "Bd", History)
    task_rows = [{"task_id": bead, "closed_at": "2026-06-02T10:00:00Z"} for bead in beads if bead != "phase"]
    monkeypatch.setattr(
        phase_report,
        "read_json",
        lambda *args, **_kwargs: (
            {"tasks": task_rows, "events": []} if args[1:3] == ("task", "history") else {"members": []}
        ),
    )

    result = phase_report.collect(fixture_env, "atm-bd", "phase", "phase")
    sprints = {sprint["id"]: sprint for sprint in result["sprints"]}
    tasks = {task["bead_id"]: task["sprint_id"] for task in result["tasks"]}
    assert set(sprints) == {"phase", "phase.wave-1", "phase.wave-2"}
    assert sprints["phase"]["children"] == ["phase.dev-unwaved"]
    assert sprints["phase.wave-1"]["children"] == ["phase.dev-1"]
    assert sprints["phase.wave-2"]["children"] == ["phase.dev-2"]
    assert tasks == {
        "phase.dev-1": "phase.wave-1",
        "phase.dev-2": "phase.wave-2",
        "phase.dev-unwaved": "phase",
    }


def test_unknown_root_is_refused_with_remedy(fixture_env: Path) -> None:
    with pytest.raises(phase_report.CollectError) as err:
        phase_report.collect(fixture_env, "atm-bd", "p7", "nope")
    assert "nope" in err.value.reason
    assert err.value.remedy == "pass the id of an existing phase root bead"


def test_assignee_compare_uses_same_agent_team_semantics() -> None:
    task = {
        "bead_id": "b1",
        "task_id": "t1",
        "agent": "comp@team",
        "assigned_at": None,
        "started_at": None,
        "closed_at": None,
    }
    bead = {"b1": {"id": "b1", "assignee": "comp", "status": "open"}}
    assert phase_report.discrepancies([task], bead, [], [], {}, "team") == []
    task["agent"] = "comp@other"
    assert phase_report.discrepancies([task], bead, [], [], {}, "team")[0]["kind"] == "claim-agent-mismatch"


def test_findings_triage_rows_ratios_and_discrepancies() -> None:
    beads = {b["id"]: b for b in json.loads((FIXTURE / "findings-beads.json").read_text())}
    report = phase_report.findings(beads, ["s1"], lambda p: p if p == "s1" else None)
    sprint, end = report["sections"]
    assert sprint["triage"][:2] == [
        {
            "finding": "s1-f1",
            "call": "fix",
            "fix_bead": "fx1",
            "reason": "src/p.py:12 strips tabs",
            "decided_by": "end-fixes",
        },
        {
            "finding": "s1-f2",
            "call": "not recorded",
            "fix_bead": "fx2",
            "reason": "fix fx2",
            "decided_by": "not recorded",
        },
    ]
    assert sprint["ratio"] == {"findings": 3, "triaged": 2, "fix_calls": 2, "fix_beads": 3, "per_fix": 1.0}
    assert end["id"] == "phase-end"
    assert end["triage"] == [
        {
            "finding": "s2-f1",
            "call": "declined",
            "fix_bead": None,
            "reason": "duplicate of s1-f1 at src/p.py:12",
            "decided_by": "end-fixes",
        }
    ]
    assert end["ratio"] == {"findings": 1, "triaged": 1, "fix_calls": 0, "fix_beads": 0, "per_fix": "not recorded"}
    assert report["ratio"] == {"findings": 4, "triaged": 3, "fix_calls": 2, "fix_beads": 3, "per_fix": 1.33}
    assert report["gaps"] == [
        {
            "kind": "finding-closed-no-triage-reason",
            "bead_id": "s1-f2",
            "task_id": "",
            "detail": "no triage_reason; fix fx2",
        },
        {"kind": "sprint-one-fix-per-finding", "bead_id": "s1", "task_id": "", "detail": "1:1"},
    ]


def test_collect_excludes_findings_from_task_scope_but_keeps_triage(
    fixture_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    load = phase_report.load_beads

    def add_rows(beads_dir: Path, phase: str) -> dict:
        beads = load(beads_dir, phase)
        beads.update(
            {
                "p7-f": {
                    "id": "p7-f",
                    "parent": "p7",
                    "status": "closed",
                    "labels": ["stage:finding"],
                    "metadata": {"triage_bead": "p7.review"},
                },
                "p7-review-f": {
                    "id": "p7-review-f",
                    "parent": "p7",
                    "status": "closed",
                    "labels": ["stage:review"],
                    "metadata": {"triage_bead": "p7.review"},
                },
                "p7-triage": {
                    "id": "p7-triage",
                    "parent": "p7.sprint-1",
                    "status": "closed",
                    "labels": ["stage:triage"],
                },
            }
        )
        return beads

    monkeypatch.setattr(phase_report, "load_beads", add_rows)
    result = phase_report.collect(fixture_env, "atm-bd", "p7", "p7")
    actual = [
        (d["kind"], d["bead_id"])
        for d in result["discrepancies"]
        if d["kind"] == "bead-closed-no-task-close" and d["bead_id"] in {"p7-f", "p7-review-f", "p7-triage"}
    ]
    assert actual == [("bead-closed-no-task-close", "p7-triage")]
    triage = next(
        row for section in result["findings"]["sections"] for row in section["triage"] if row["finding"] == "p7-f"
    )
    assert triage["decided_by"] == "p7.review"


def test_findings_include_triaged_review_beads() -> None:
    triage = {
        "abd-c-4-f2": "abd-c-4.group-triage",
        "abd-vgup": "abd-phase-c.end-fixes",
        "abd-phase-c-review-f1": "abd-phase-c.end-fixes",
        "abd-c-readability-f1": "abd-phase-c.end-fixes.readability-r1-triage",
    }
    beads = {
        bead: {
            "id": bead,
            "labels": ["stage:review" if bead == "abd-vgup" else "stage:finding"],
            "metadata": {"triage_bead": decided_by},
        }
        for bead, decided_by in triage.items()
    }
    report = phase_report.findings(beads, [], lambda _: None)
    rows = {row["finding"]: row["decided_by"] for section in report["sections"] for row in section["triage"]}
    assert rows == triage


def test_deferred_rows_reason_fallback_and_missing_reason_discrepancy() -> None:
    beads = json.loads((FIXTURE / "deferred-beads.json").read_text())
    rows, gaps = phase_report.deferred(beads, {"s1", "s2", "s3"})
    assert rows == [
        {"id": "s1", "title": "Sprint one", "reason": "blocked on upstream release"},
        {"id": "s2", "title": "Sprint two", "reason": "waiting on owner"},
    ]
    assert gaps == [
        {"kind": "deferred-without-reason", "bead_id": "s2", "task_id": "", "detail": "no metadata.deferred_reason"}
    ]
    beads[1].pop("notes")
    assert phase_report.deferred(beads, {"s2"})[0][0]["reason"] == "not recorded"
