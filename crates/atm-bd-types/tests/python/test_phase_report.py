"""phase_report: layout() from phase.json data, and the committed example pages regenerate byte for byte."""

import copy
import itertools
import json
import shutil
from pathlib import Path

import pytest
from atm_bd import phase_report

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "phase_report"
TZ = "America/Los_Angeles"


def load(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def bars(layout: dict, sprint: dict | None = None):
    for block in [sprint] if sprint else layout["sprints"]:
        for group in block["groups"]:
            for row in group["agents"]:
                yield from row["bars"]


@pytest.mark.parametrize("name", ["sample-phase", "big-phase"])
def test_committed_page_regenerates_without_diff(name: str, tmp_path: Path) -> None:
    if shutil.which("sc-compose") is None:
        pytest.skip("sc-compose not on PATH (CI installs the pinned 1.9.0)")
    src = tmp_path / f"{name}.json"
    shutil.copyfile(FIXTURES / src.name, src)
    phase_report.render(src, tmp_path / f"{name}.html", TZ)
    expected = (FIXTURES / f"{name}.html").read_text(encoding="utf-8")
    actual = (tmp_path / f"{name}.html").read_text(encoding="utf-8")
    assert actual == expected, f"regenerate with: python -m atm_bd.phase_report {name}.json {name}.html --tz {TZ}"
    assert f"python -m atm_bd.phase_report {name}.json {name}.html --tz {TZ}" in actual


@pytest.mark.parametrize(("name", "sprints"), [("sample-phase", 3), ("big-phase", 15)])
def test_summary_has_one_row_per_sprint(name: str, sprints: int) -> None:
    phase = load(name)
    out = phase_report.layout(phase, TZ)
    rows = out["summary"]["rows"]
    assert [r["id"] for r in rows] == [s["id"] for s in phase["sprints"]]
    assert len(rows) == sprints == len(out["sprints"])
    assert [r["open"] for r in rows] == [not s.get("closed_at") for s in phase["sprints"]]


@pytest.mark.parametrize("name", ["sample-phase", "big-phase"])
def test_groups_ordered_idle_agents_not_rows_and_lanes_never_overlap(name: str) -> None:
    out = phase_report.layout(load(name), TZ)
    for block in out["sprints"]:
        roles = [g["role"] for g in block["groups"]]
        assert roles == [r for r in phase_report.ROLE_KEYS if r in roles]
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
    out = phase_report.layout(phase, TZ)
    every = {b["task"]: b for b in bars(out)}
    assert len(every) == len(phase["tasks"])
    for bar in every.values():
        assert bar["card"]["desc"] == phase["beads"].get(bar["bead"], {}).get("description", "")
    assert every["t201"]["outcome"] == "cancelled"
    assert every["t301"]["outcome"] == "refused"
    assert every["t304"]["flag"] and every["t305"]["flag"]
    assert {d["bar"] for d in out["discrepancies"]} <= {b["id"] for b in every.values()}


def test_layout_does_not_mutate_phase() -> None:
    phase = load("sample-phase")
    before = copy.deepcopy(phase)
    phase_report.layout(phase, TZ)
    assert phase == before


def test_missing_sc_compose_is_a_typed_refusal_with_remedy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(phase_report.shutil, "which", lambda _: None)
    with pytest.raises(phase_report.ReportRenderError) as caught:
        phase_report.render(FIXTURES / "sample-phase.json", tmp_path / "out.html", TZ)
    assert caught.value.reason.startswith("SC-COMPOSE MISSING")
    assert caught.value.remedy == "install sc-compose 1.9.0, then rerun."
    assert not (tmp_path / "out.html").exists()
