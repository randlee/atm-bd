from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

from atm_bd import phase
from atm_bd.command import Ok
from atm_bd.phase import main_repo


def test_main_repo_defaults_to_registration_cwd_and_honors_external_repo(tmp_path: Path) -> None:
    config = SimpleNamespace(external_repo=None)
    assert main_repo(config, tmp_path) == tmp_path
    config.external_repo = "../code"
    assert main_repo(config, tmp_path) == (tmp_path / "../code").resolve()


def test_unreadable_and_malformed_phase_file_refuse_with_remedy(tmp_path: Path) -> None:
    from atm_bd.phase import _raw, load
    from atm_bd_types import ErrorId, Refusal

    path = tmp_path / ".atm-bd" / "phase-p.toml"
    for content in (None, "invalid = ["):
        if content is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        for refusal in (_raw(path), load(tmp_path, "p")):
            assert isinstance(refusal, Refusal)
            assert refusal.id == ErrorId.PHASE_CONFIG_INVALID
            assert str(path) in refusal.message()
            assert "Fix or restore the phase file" in refusal.message()


def test_code_repository_accepts_a_non_github_origin(tmp_path):
    # Owner 12-20 ("option" changes): --phase no longer refuses a non-GitHub origin; the github collector says so.
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "remote", "add", "origin", "https://gitlab.com/o/r.git"], check=True)
    assert phase.code_repository(tmp_path, None) == Ok(str(tmp_path.resolve()))
