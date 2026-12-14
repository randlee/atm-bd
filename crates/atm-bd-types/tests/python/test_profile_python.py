import runpy
from pathlib import Path

import pytest

HELPER = Path(__file__).resolve().parents[2] / "python/atm_bd/skills/atm-beads/scripts/profile-python.py"
selected = runpy.run_path(str(HELPER))["selected"]


def _profile(repo, home, name, dist="example"):
    skill = repo / ".claude/skills" / name / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nversion: 1.2.3\n---\n")
    (repo / ".atm-bd" / name / "roles").mkdir(parents=True)
    env = home / ".local/share/atm-bd/venvs" / (dist + "-1.2.3")
    (env / "bin").mkdir(parents=True, exist_ok=True)
    (env / "bin/python").touch()
    metadata = env / "lib/python3.11/site-packages" / (dist + "-1.2.3.dist-info")
    metadata.mkdir(parents=True, exist_ok=True)
    (metadata / "entry_points.txt").write_text(f"[atm_bd.plugins]\n{name} = module:Profile\n")
    return env / "bin/python"


def test_profile_selection_requires_unambiguous_profile(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("ATM_BD_PROFILE", raising=False)
    repo = tmp_path / "repo"
    first = _profile(repo, tmp_path / "home", "first", "one")
    assert selected(repo) == first
    second = _profile(repo, tmp_path / "home", "second", "two")
    with pytest.raises(ValueError, match="set ATM_BD_PROFILE"):
        selected(repo)
    monkeypatch.setenv("ATM_BD_PROFILE", "second")
    assert selected(repo) == second


def test_profile_selection_refuses_absent_or_ambiguous_wheel(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    repo = tmp_path / "repo"
    _profile(repo, tmp_path / "home", "first", "one")
    _profile(repo, tmp_path / "home", "second", "two")
    metadata = (
        tmp_path
        / "home/.local/share/atm-bd/venvs/two-1.2.3/lib/python3.11/site-packages/two-1.2.3.dist-info/entry_points.txt"
    )
    metadata.write_text("[atm_bd.plugins]\nfirst = module:Profile\n")
    with pytest.raises(ValueError, match="found 2"):
        selected(repo, "first")
    metadata.write_text("[atm_bd.plugins]\nother = module:Profile\n")
    with pytest.raises(ValueError, match="found 0"):
        selected(repo, "second")
