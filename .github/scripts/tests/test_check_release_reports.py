from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_release_reports


def _fixture(root: Path) -> Path:
    for profile in ("atm-bd-lite", "second-profile"):
        (root / "plugins" / profile).mkdir(parents=True)
        (root / "plugins" / profile / "profile.toml").write_text('name = "sample"\n')
        report = root / "site/reports/v1.2.3" / profile
        report.mkdir(parents=True)
        (report / "compiler.html").write_text("<html></html>")
        (report / "compiler.json").write_text(json.dumps({"issues": []}))
        (report / "install.html").write_text(
            '<meta name="report-status" content="pass">'
        )
    return root


def test_release_report_gate_passes_and_names_missing_or_failing_reports(tmp_path):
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
