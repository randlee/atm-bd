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


def test_primary_root_from_primary_worktree_and_subdirectory(tmp_path):
    import subprocess

    primary_root = runpy.run_path(str(HELPER))["primary_root"]
    primary = tmp_path / "primary"
    subprocess.run(["git", "init", "-q", str(primary)], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(primary),
            "-c",
            "user.name=T",
            "-c",
            "user.email=t@t",
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            "b",
        ],
        check=True,
    )
    subprocess.run(["git", "-C", str(primary), "worktree", "add", "-q", "-b", "w", str(tmp_path / "wt")], check=True)
    (tmp_path / "wt/sub").mkdir()
    for start in (primary, tmp_path / "wt", tmp_path / "wt/sub"):
        assert primary_root(start) == primary.resolve()
    with pytest.raises(ValueError, match="REPO_NOT_FOUND: .* pass an explicit path"):
        primary_root(tmp_path)


def test_atm_bd_root_from_worktree_and_outside(tmp_path, monkeypatch, capsys):
    import subprocess

    from atm_bd import cli

    primary = tmp_path / "primary"
    subprocess.run(["git", "init", "-q", str(primary)], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(primary),
            "-c",
            "user.name=T",
            "-c",
            "user.email=t@t",
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            "b",
        ],
        check=True,
    )
    subprocess.run(["git", "-C", str(primary), "worktree", "add", "-q", "-b", "w", str(tmp_path / "wt")], check=True)
    monkeypatch.chdir(tmp_path / "wt")
    assert cli.main(["root"]) == 0
    assert capsys.readouterr().out.strip() == str(primary.resolve())
    assert cli.main(["root", str(tmp_path)]) == 1
    assert "REPO_NOT_FOUND" in capsys.readouterr().err
