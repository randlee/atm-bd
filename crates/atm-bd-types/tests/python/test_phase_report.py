"""phase_report: collect() golden phase.json, layout(), and collect -> layout -> render regenerates the committed pages (abd-au6.1, abd-au6.2)."""

import copy
import itertools
import json
import os
import shutil
from pathlib import Path

import pytest
from atm_bd import phase_report, phase_report_layout

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "phase_report"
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
    phase_report_layout.render(src, tmp_path / f"{name}.html", TZ)
    expected = (FIXTURES / f"{name}.html").read_text(encoding="utf-8")
    actual = (tmp_path / f"{name}.html").read_text(encoding="utf-8")
    assert actual == expected, (
        f"regenerate with: python -m atm_bd.phase_report_layout {name}.json {name}.html --tz {TZ}"
    )
    assert f"python -m atm_bd.phase_report_layout {name}.json {name}.html --tz {TZ}" in actual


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
    assert {d["bar"] for d in out["discrepancies"]} <= {b["id"] for b in every.values()}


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
    assert caught.value.remedy == "install sc-compose 1.9.0, then rerun."
    assert not (tmp_path / "out.html").exists()


def test_collect_layout_render_regenerates_committed_page(fixture_env: Path) -> None:
    if shutil.which("sc-compose") is None:
        pytest.skip("sc-compose not on PATH (CI installs the pinned 1.9.0)")
    src = fixture_env / "collected-phase.json"
    src.write_text(json.dumps(phase_report.collect(fixture_env, "atm-bd", "p7", "p7"), indent=2) + "\n")
    phase_report_layout.render(src, fixture_env / "collected-phase.html", TZ)
    expected = (FIXTURES / "collected-phase.html").read_text(encoding="utf-8")
    assert (fixture_env / "collected-phase.html").read_text(encoding="utf-8") == expected
