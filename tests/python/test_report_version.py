from pathlib import Path

import pytest
from atm_bd import cli
from atm_bd.cron_errors import CommandFailure


def test_report_version_uses_project_file_and_explicit_override(tmp_path: Path):
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "1.2.3"\n')
    override = tmp_path / "other.toml"
    override.write_text('[project]\nversion = "2.0.0"\n')
    assert cli._reports_version(tmp_path) == "v1.2.3"
    assert cli._reports_version(tmp_path, override) == "v2.0.0"


def test_report_version_refuses_missing_or_invalid_file(tmp_path: Path):
    with pytest.raises(CommandFailure, match=r"REPORT_VERSION_INVALID: .*missing.toml.*--pyproject"):
        cli._reports_version(tmp_path, Path("missing.toml"))
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "bad"\n')
    with pytest.raises(CommandFailure, match="REPORT_VERSION_INVALID"):
        cli._reports_version(tmp_path)
