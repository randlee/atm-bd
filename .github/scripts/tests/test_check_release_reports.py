from __future__ import annotations

import json
import sys
import subprocess
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_release_reports


def _fixture(root: Path) -> Path:
    for profile in ("atm-bd-lite", "second-profile"):
        (root / "plugins" / profile).mkdir(parents=True)
        (root / "plugins" / profile / "profile.toml").write_text(f'name = "{profile}"\n')
        report = root / "site/reports/v1.2.3" / profile
        report.mkdir(parents=True)
        (report / "compiler.html").write_text("<html></html>")
        (report / "compiler.json").write_text(json.dumps({"issues": []}))
        (report / "install.html").write_text(
            '<meta name="report-status" content="pass">'
        )
    return root


def test_release_report_gate_passes_and_names_missing_or_failing_reports(tmp_path, monkeypatch):
    monkeypatch.setattr(check_release_reports, "profiles", lambda root: ["atm-bd-lite", "second-profile"])
    monkeypatch.setattr(check_release_reports.subprocess, "run", lambda *a, **k: type("Result", (), {"stdout": ""})())
    root = _fixture(tmp_path)
    assert check_release_reports.check(root, "1.2.3") is None

    missing = root / "site/reports/v1.2.3/second-profile/install.html"
    missing.unlink()
    assert check_release_reports.check(root, "v1.2.3") == (
        "RELEASE_REPORT_MISSING: site/reports/v1.2.3/second-profile/install.html; "
        f"run: {check_release_reports.GENERATE}"
    )

    missing.write_text('<meta name="report-status" content="pass">')
    compiler = root / "site/reports/v1.2.3/atm-bd-lite/compiler.json"
    compiler.write_text(json.dumps({"issues": [{"status": "FAIL"}]}))
    assert check_release_reports.check(root, "1.2.3") == (
        "RELEASE_REPORT_ISSUES: site/reports/v1.2.3/atm-bd-lite/compiler.json has 1 issue(s); "
        f"run: {check_release_reports.GENERATE}"
    )


def test_phase_report_required_for_new_phase_file(tmp_path, monkeypatch):
    monkeypatch.setattr(check_release_reports, "profiles", lambda root: ["atm-bd-lite", "second-profile"])
    root = _fixture(tmp_path)
    def git(*args):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
    git("init")
    git("config", "user.email", "test@example.invalid")
    git("config", "user.name", "Test")
    git("add", ".")
    git("commit", "-m", "base")
    git("tag", "v1.0.0")
    (root / ".atm-bd").mkdir()
    (root / ".atm-bd/phase-example.toml").write_text('phase = "example"\n')
    git("add", ".atm-bd/phase-example.toml")
    git("commit", "-m", "phase")
    git("tag", "v1.2.3")
    assert "PHASE_REPORT_MISSING" in check_release_reports.check(root, "1.2.3")
    report = root / "site/reports/v1.2.3/atm-bd-lite/phase-example"
    report.mkdir(parents=True)
    (report / "index.html").write_text("report")
    (report / "phase.json").write_text("{}")
    assert check_release_reports.check(root, "1.2.3") is None
