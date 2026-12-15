from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest
from atm_bd import site_build


def write(path: Path, text: str = "<title>report</title>") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    reports = tmp_path / "site" / "reports"
    write(reports / "v0.25.9" / "atm-bd-lite" / "phase-a" / "index.html")
    write(reports / "v0.25.10" / "atm-bd-lite" / "phase-b" / "index.html")
    write(reports / "v0.25.10" / "atm-bd-lite" / "phase-c" / "index.html")
    write(reports / "v0.25.10" / "other-profile" / "compiler.html")
    write(reports / "v0.25.11" / "atm-bd-lite" / "install.html")
    monkeypatch.setattr(sys, "argv", ["site_build", "--root", str(tmp_path)])
    site_build.main()
    return (reports / "index.html").read_text(encoding="utf-8")


def test_reports_index_lists_phase_reports_newest_first(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    index = build(tmp_path, monkeypatch)
    section = index.split("<h2>Phase reports</h2>", 1)[1].split("</ul>", 1)[0]
    assert re.findall(r'<a href="([^"]+)">([^<]+)</a>', section) == [
        ("v0.25.10/atm-bd-lite/phase-c/index.html", "v0.25.10 · atm-bd-lite · phase-c"),
        ("v0.25.10/atm-bd-lite/phase-b/index.html", "v0.25.10 · atm-bd-lite · phase-b"),
        ("v0.25.9/atm-bd-lite/phase-a/index.html", "v0.25.9 · atm-bd-lite · phase-a"),
    ]
    for href, _ in re.findall(r'<a href="([^"]+)">([^<]+)</a>', section):
        assert (tmp_path / "site" / "reports" / href).is_file()


def test_reports_index_keeps_versions_without_phase_reports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    index = build(tmp_path, monkeypatch)
    versions = index.split("<h2>Phase reports</h2>", 1)[1].split("</ul>", 1)[1]
    assert re.findall(r'<h2><a href="([^"/]+)/index.html">', versions) == ["v0.25.11", "v0.25.10", "v0.25.9"]
