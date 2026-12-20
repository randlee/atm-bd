"""phase_report_layout: design D2 Gantt layout() and render() with one shared CSS/JS copy per site."""

import copy
import itertools
import json
import shutil
from pathlib import Path

import pytest
from atm_bd import phase_report_layout

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "phase_report"
TZ = "America/Los_Angeles"


def load(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def bars(layout: dict):
    for block in layout["sprints"]:
        for group in block["groups"]:
            for row in group["agents"]:
                yield from row["bars"]


def test_empty_phase_has_empty_gantt_layout() -> None:
    phase = {
        "phase": "d",
        "team": "atm-bd",
        "root": "abd-phase-d",
        "generated_at": "2026-12-19T00:00:00+00:00",
        "sprints": [],
        "tasks": [],
        "beads": {},
        "findings": [],
        "deferred": [],
    }
    out = phase_report_layout.layout(phase, TZ)
    assert out["sprints"] == []
    assert out["summary"]["rows"] == []
    assert out["meta"]["elapsed"] == "0m"


@pytest.mark.parametrize(("name", "sprints"), [("sample-phase", 3), ("big-phase", 15)])
def test_summary_has_one_row_per_sprint(name: str, sprints: int) -> None:
    phase = load(name)
    out = phase_report_layout.layout(phase, TZ)
    rows = out["summary"]["rows"]
    assert [r["id"] for r in rows] == [s["id"] for s in phase["sprints"]]
    assert len(rows) == sprints == len(out["sprints"])
    assert [r["open"] for r in rows] == [not s.get("closed_at") for s in phase["sprints"]]


@pytest.mark.parametrize("name", ["sample-phase", "big-phase"])
def test_groups_ordered_idle_agents_not_rows_and_lanes_never_overlap(name: str) -> None:
    out = phase_report_layout.layout(load(name), TZ)
    for block in out["sprints"]:
        roles = [g["role"] for g in block["groups"]]
        assert roles == [r for r in phase_report_layout.ROLE_KEYS if r in roles]
        drawn = {row["name"] for g in block["groups"] for row in g["agents"]}
        assert drawn.isdisjoint(block["idle"])
        for group in block["groups"]:
            for row in group["agents"]:
                assert row["bars"]
                by_lane: dict[int, list] = {}
                for bar in row["bars"]:
                    by_lane.setdefault(bar["top"], []).append((bar["xl"], bar["xl"] + bar["wl"]))
                for spans in by_lane.values():
                    spans.sort()
                    assert all(a[1] <= b[0] + 1e-3 for a, b in itertools.pairwise(spans))


def test_cards_carry_bead_description_and_sample_states() -> None:
    phase = load("sample-phase")
    out = phase_report_layout.layout(phase, TZ)
    every = {b["task"]: b for b in bars(out)}
    assert len(every) == len(phase["tasks"])
    for bar in every.values():
        assert bar["card"]["desc"] == phase["beads"].get(bar["bead"], {}).get("description", "")
    assert every["t201"]["outcome"] == "cancelled"
    assert every["t301"]["outcome"] == "refused"
    assert every["t304"]["flag"] and every["t305"]["flag"]


def test_layout_does_not_mutate_phase() -> None:
    phase = load("sample-phase")
    before = copy.deepcopy(phase)
    phase_report_layout.layout(phase, TZ)
    assert phase == before


def test_missing_sc_compose_is_a_typed_refusal_with_remedy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(phase_report_layout.shutil, "which", lambda _: None)
    with pytest.raises(phase_report_layout.ReportRenderError) as caught:
        phase_report_layout.render(FIXTURES / "sample-phase.json", tmp_path / "out.html", TZ)
    assert caught.value.reason.startswith("SC-COMPOSE MISSING")
    assert not (tmp_path / "out.html").exists()


def test_reports_share_one_script_and_stylesheet(tmp_path: Path) -> None:
    if shutil.which("sc-compose") is None:
        pytest.skip("sc-compose not on PATH (CI installs the pinned 1.9.0)")
    pages = [tmp_path / "reports" / v / "atm-bd-lite" / "phase-x" / "gantt.html" for v in ("v1", "v2")]
    for page in pages:
        page.parent.mkdir(parents=True)
        phase_report_layout.render(FIXTURES / "sample-phase.json", page, TZ)
        html = page.read_text(encoding="utf-8")
        assert "<script>" not in html
        assert '<script src="../../../assets/phase-report.js"></script>' in html
        assert '<link rel="stylesheet" href="../../../assets/phase-report.css">' in html
    assets = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("phase-report.*"))
    assert assets == ["reports/assets/phase-report.css", "reports/assets/phase-report.js"]
    packaged = phase_report_layout.TEMPLATE.parent / "phase-report.js"
    assert (tmp_path / "reports/assets/phase-report.js").read_bytes() == packaged.read_bytes()


def test_phase_end_task_rows_do_not_link_to_a_missing_sprint(tmp_path: Path) -> None:
    if shutil.which("sc-compose") is None:
        pytest.skip("sc-compose not on PATH (CI installs the pinned 1.9.0)")
    phase = load("sample-phase")
    task = {
        **phase["tasks"][0],
        "task_id": "phase-end-report",
        "bead_id": "phase-end-report",
        "sprint_id": None,
        "closed_at": None,
        "outcome": None,
    }
    phase["tasks"].append(task)
    phase["beads"][task["bead_id"]] = {"title": "Collect phase report", "status": "in_progress"}
    phase["discrepancies"].append(
        {
            "kind": "bead-not-closed",
            "bead_id": task["bead_id"],
            "task_id": task["task_id"],
            "detail": "bead status in_progress",
        }
    )
    source = tmp_path / "phase.json"
    source.write_text(json.dumps(phase), encoding="utf-8")
    page = tmp_path / "reports" / "phase-c" / "gantt.html"
    page.parent.mkdir(parents=True)
    phase_report_layout.render(source, page, TZ)
    html = page.read_text(encoding="utf-8")
    assert "#s//" not in html
    assert "#s/None/" not in html
