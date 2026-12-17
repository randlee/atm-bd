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
