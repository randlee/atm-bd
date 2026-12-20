from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest
from atm_bd.reports import site_build


def write(path: Path, text: str = "<title>report</title>") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    reports = tmp_path / "site" / "reports"
    write(reports / "v0.25.9" / "atm-bd-lite" / "phase-a" / "index.html")
    write(reports / "v0.25.10" / "atm-bd-lite" / "phase-b" / "index.html")
    write(reports / "v0.25.10" / "atm-bd-lite" / "phase-c" / "index.html")
    write(
        reports / "v0.25.10" / "atm-bd-lite" / "phase-c" / "phase.json", '{"generated_at": "T1", "sprints": [{}, {}]}'
    )
    write(reports / "v0.25.10" / "other-profile" / "compiler.html")
    write(reports / "v0.25.11" / "atm-bd-lite" / "install.html")
    monkeypatch.setattr(sys, "argv", ["site_build", "--root", str(tmp_path)])
    site_build.main()
    return (reports / "index.html").read_text(encoding="utf-8")


def test_reports_index_has_one_card_per_phase_report_newest_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    index = build(tmp_path, monkeypatch)
    assert "<h2>Phase reports</h2>" not in index
    assert index.index("v0.25.11") < index.index("v0.25.10") < index.index("v0.25.9")
    assert 'href="v0.25.10/atm-bd-lite/phase-b/index.html">phase-b</a>' in index
    assert 'href="v0.25.10/atm-bd-lite/phase-c/index.html">phase-c</a>' in index
    assert 'href="v0.25.9/atm-bd-lite/phase-a/index.html">phase-a</a>' in index


def test_reports_index_keeps_versions_without_phase_reports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    index = build(tmp_path, monkeypatch)
    assert re.findall(r'<h2><a href="([^"/]+)/index.html">', index) == ["v0.25.11", "v0.25.10", "v0.25.9"]
