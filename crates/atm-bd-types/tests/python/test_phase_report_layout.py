"""Exercise report layout and generated pages with controlled fixture data."""

import json
from html.parser import HTMLParser
from pathlib import Path

import pytest
from atm_bd.phase_report_layout import ROLE_KEYS, layout
from atm_bd.phase_report_render import render

ROOT = Path(__file__).resolve().parents[4]
FIXTURES = ROOT / "crates/atm-bd-types/tests/fixtures/phase_report"


class Elements(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.elements = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))


@pytest.mark.parametrize(("name", "count"), [("sample", 3), ("big", 15)])
def test_layout_and_render(name, count, tmp_path):
    source = FIXTURES / f"{name}-phase.json"
    phase = json.loads(source.read_text())
    data = layout(phase, "America/Los_Angeles")
    assert len(data["sprints"]) == count
    for sprint in data["sprints"]:
        assert [g["role"] for g in sprint["groups"]] == sorted(
            (g["role"] for g in sprint["groups"]), key=ROLE_KEYS.index
        )
        for group in sprint["groups"]:
            for agent in group["agents"]:
                assert agent["name"] not in sprint["idle"]
                for bar in agent["bars"]:
                    assert bar["card"]["desc"] == phase["beads"][bar["bead"]]["description"]
                    for other in agent["bars"]:
                        if bar is not other and bar["top"] == other["top"]:
                            assert (
                                bar["xl"] + bar["wl"] <= other["xl"] + 0.001
                                or other["xl"] + other["wl"] <= bar["xl"] + 0.001
                            )
    render(source, tmp_path, "America/Los_Angeles")
    summary = Elements((tmp_path / "index.html").read_text())
    links = [attrs.get("href") for tag, attrs in summary.elements if tag == "a"]
    assert all(f"sprint-{s['id']}.html" in links for s in phase["sprints"])
    combined = Elements((tmp_path / "all-sprints.html").read_text())
    assert sum(tag == "section" and attrs.get("id", "").startswith("b-") for tag, attrs in combined.elements) == count
    ids = {attrs["id"] for _, attrs in combined.elements if "id" in attrs}
    assert all(
        attrs["href"][1:] in ids
        for tag, attrs in combined.elements
        if tag == "a" and attrs.get("href", "").startswith("#bar-")
    )


def test_sample_states():
    phase = json.loads((FIXTURES / "sample-phase.json").read_text())
    data = layout(phase, "America/Los_Angeles")
    bars = {
        bar["task"]: bar
        for sprint in data["sprints"]
        for group in sprint["groups"]
        for agent in group["agents"]
        for bar in agent["bars"]
    }
    assert bars["t201"]["outcome"] == "cancelled"
    assert bars["t301"]["outcome"] == "refused"
    assert bars["t304"]["flag"] and bars["t304"]["outcome"] == "open"
    assert bars["t305"]["flag"] and bars["t305"]["outcome"] == "open"


@pytest.mark.parametrize(
    ("name", "destination"),
    [("sample", "site/reports/fixtures/sample"), ("big", "site/reports/0.25.5/atm-bd-lite/example")],
)
def test_committed_pages_are_regenerated(name, destination, tmp_path, monkeypatch):
    source = Path("crates/atm-bd-types/tests/fixtures/phase_report") / f"{name}-phase.json"
    target = Path(destination)
    fixture = tmp_path / source
    fixture.parent.mkdir(parents=True)
    fixture.write_bytes((ROOT / source).read_bytes())
    monkeypatch.chdir(tmp_path)
    render(source, target, "America/Los_Angeles")
    expected = ROOT / target
    assert {p.name for p in target.glob("*.html")} == {p.name for p in expected.glob("*.html")}
    for page in target.glob("*.html"):
        assert page.read_bytes() == (expected / page.name).read_bytes()
