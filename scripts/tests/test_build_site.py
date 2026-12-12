from __future__ import annotations

import importlib.util
import re
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "build-site.py"
SPEC = importlib.util.spec_from_file_location("build_site", SCRIPT)
assert SPEC and SPEC.loader
build_site = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build_site)


def _report(path: Path, title: str, body: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"<!doctype html><html><head><title>{title}</title></head><body>{body}</body></html>"
    )


def test_builds_version_profile_and_leaf_report_indexes(tmp_path, monkeypatch):
    site = tmp_path / "site"
    reports = site / "reports"
    for path in (
        site / "index.html",
        site / "announcements/index.html",
        site / "diagrams/index.html",
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("<html></html>")
    _report(reports / "v0.25.9/atm-bd-lite/compiler.html", "Compiler 0.25.9")
    _report(reports / "v0.25.9/atm-bd-lite/phase-example/index.html", "Phase example")
    _report(reports / "v0.25.9/atm-bd-lite/phase-example/sprint-1.html", "Sprint 1")
    _report(reports / "v0.25.10/atm-bd-lite/install.html", "Install 0.25.10")
    _report(reports / "v0.25.10/other-profile/compiler.html", "Other compiler")
    _report(
        reports / "prerelease/v0.25.10-rc.1/atm-bd-lite/compiler.html",
        "Compiler 0.25.10 rc.1",
    )
    monkeypatch.setattr(build_site, "ROOT", tmp_path)
    monkeypatch.setattr(build_site, "SITE", site)

    assert build_site.build_reports() == 5
    root_index = reports / "index.html"
    older = reports / "v0.25.9/index.html"
    newer = reports / "v0.25.10/index.html"
    lite_older = reports / "v0.25.9/atm-bd-lite/index.html"
    other_newer = reports / "v0.25.10/other-profile/index.html"
    prerelease = reports / "prerelease/v0.25.10-rc.1/index.html"
    assert all(
        path.is_file()
        for path in (root_index, older, newer, lite_older, other_newer, prerelease)
    )

    root_text = root_index.read_text()
    ordered_cards = re.findall(r'<h2><a href="([^"]+)"', root_text)
    assert ordered_cards == [
        "v0.25.10/index.html",
        "prerelease/v0.25.10-rc.1/index.html",
        "v0.25.9/index.html",
    ]
    assert 'href="v0.25.10/atm-bd-lite/index.html"' in root_text
    assert 'href="v0.25.10/other-profile/index.html"' in root_text
    assert 'href="atm-bd-lite/index.html"' in newer.read_text()
    assert 'href="other-profile/index.html"' in newer.read_text()

    profile_text = lite_older.read_text()
    assert 'href="compiler.html"' in profile_text
    assert 'href="phase-example/index.html"' in profile_text
    assert "sprint-1.html" not in profile_text
    assert "Phase example" in profile_text

    indexes = list(reports.rglob("index.html"))
    for index in indexes:
        for href in re.findall(r'href="([^"]+)"', index.read_text()):
            if not href.startswith(("http://", "https://", "#")):
                assert (index.parent / href).is_file(), f"{index}: unresolved {href}"

    assert build_site.build_reports() == 5
    assert "sprint-1.html" not in lite_older.read_text()
