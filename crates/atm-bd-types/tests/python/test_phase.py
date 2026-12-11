from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from atm_bd.phase import main_repo


def test_main_repo_defaults_to_registration_cwd_and_honors_external_repo(tmp_path: Path) -> None:
    config = SimpleNamespace(external_repo=None)
    assert main_repo(config, tmp_path) == tmp_path
    config.external_repo = "../code"
    assert main_repo(config, tmp_path) == (tmp_path / "../code").resolve()
