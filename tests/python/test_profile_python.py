import runpy
import subprocess
import sys
from pathlib import Path

import pytest

HELPER = Path(__file__).resolve().parents[2] / "python/atm_bd/skills/atm-beads/scripts/profile-python.py"
OWNER = runpy.run_path(str(HELPER))
selected, repo_root = OWNER["selected"], OWNER["repo_root"]


def _primary_and_worktree(tmp_path):
    primary, worktree = tmp_path / "primary", tmp_path / "worktree"
    subprocess.run(["git", "init", "-q", str(primary)], check=True)
    git = ["git", "-C", str(primary), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "base"], check=True)
    subprocess.run([*git, "worktree", "add", "-q", "-b", "sprint", str(worktree)], check=True)
    (worktree / "sub").mkdir()
    return primary.resolve(), worktree.resolve()


@pytest.mark.records("ADR-ABD-0001")
def test_repo_root_is_the_primary_checkout_from_a_worktree_or_subdirectory(tmp_path):
    primary, worktree = _primary_and_worktree(tmp_path)
    assert [repo_root(path) for path in (primary, worktree, worktree / "sub")] == [primary] * 3
    assert repo_root(worktree / "sub", primary=False) == worktree


@pytest.mark.records("ADR-ABD-0001")
def test_repo_root_outside_a_checkout_returns_directory(tmp_path):
    assert repo_root(tmp_path) == tmp_path.resolve()
    assert repo_root(tmp_path, primary=False) == tmp_path.resolve()


@pytest.mark.records("ADR-ABD-0001")
def test_repo_root_when_git_is_missing_returns_directory(tmp_path, monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(OWNER["subprocess"], "run", missing)
    assert repo_root(tmp_path) == tmp_path.resolve()
    assert repo_root(tmp_path, primary=False) == tmp_path.resolve()


@pytest.mark.records("ADR-ABD-0001", "REQ-ABD-0081")
def test_env_from_a_worktree_comes_from_the_primary_install_record(tmp_path):
    primary, worktree = _primary_and_worktree(tmp_path)
    python = _profile(primary, tmp_path / "home", "lite")
    stale_python = _profile(worktree, tmp_path / "home", "lite", "stale", version="0.0.1")
    assert stale_python != python
    env = {"HOME": str(tmp_path / "home"), "PATH": "/usr/bin:/bin"}
    result = subprocess.run(
        [sys.executable, str(HELPER), "lite"],
        check=False,
        cwd=worktree / "sub",
        env=env,
        capture_output=True,
        text=True,
    )
    assert (result.returncode, result.stdout.strip()) == (0, str(python)), result.stderr


@pytest.mark.records("ADR-ABD-0001")
def test_queues_from_a_worktree_uses_primary_phase_repository(tmp_path, monkeypatch):
    from atm_bd import cli
    from atm_bd.orchestration import queues
    from atm_bd.profile import CoreProfile

    primary, worktree = _primary_and_worktree(tmp_path)
    (primary / ".atm-bd").mkdir()
    (primary / ".atm-bd/phase-p.toml").write_text(
        'phase = "p"\nteam = "team"\nphase-lead = "lead"\nintegration_branch = "main"\n[plugin]\nprofile = "stub"\n'
    )
    seen = []
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"stub": primary})
    monkeypatch.setattr(cli.plugins, "resolve", lambda *_args, **_kwargs: CoreProfile())
    monkeypatch.setattr(queues, "main", lambda args, *, repo_root: seen.append((args.phase, repo_root)) or 0)
    monkeypatch.chdir(worktree)
    assert cli.main(["queues", "--phase", "p"]) == 0
    assert seen == [("p", primary)]


@pytest.mark.records("ADR-ABD-0001")
@pytest.mark.parametrize("operation", ["config", "verify", "stop"])
def test_phase_entry_points_from_a_worktree_use_primary(tmp_path, monkeypatch, operation):
    from atm_bd import cli

    primary, worktree = _primary_and_worktree(tmp_path)
    observed = []

    class ReachedPrimary(Exception):
        pass

    def capture(repo, *_args, **_kwargs):
        observed.append(repo)
        raise ReachedPrimary

    monkeypatch.chdir(worktree)
    if operation == "config":
        monkeypatch.setattr(cli.phase, "load", capture)
    elif operation == "verify":
        monkeypatch.setattr(cli, "_load", lambda _name, repo, *_args: capture(repo))
    else:
        monkeypatch.setattr(cli.phase, "load_identity_for_stop", capture)
    with pytest.raises(ReachedPrimary):
        if operation == "config":
            cli._config("p", None)
        elif operation == "verify":
            cli.verify("p")
        else:
            cli.stop("p")
    assert observed == [primary]


@pytest.mark.records("ADR-ABD-0001")
@pytest.mark.parametrize("command", ["compile", "instructions"])
def test_compile_and_instructions_from_a_worktree_use_primary(tmp_path, monkeypatch, command):
    from atm_bd import cli

    primary, worktree = _primary_and_worktree(tmp_path)
    observed = []
    monkeypatch.chdir(worktree)
    if command == "compile":
        monkeypatch.setattr(cli, "compile_profile", lambda _name, repo, **_kwargs: observed.append(repo) or 0)
        argv = ["compile", "stub"]
    else:
        monkeypatch.setattr(cli, "_hook_input", dict)
        monkeypatch.setattr(cli.instructions, "resolve", lambda repo, *_: observed.append(repo) or [])
        argv = ["instructions", "--harness", "claude"]
    assert cli.main(argv) == 0
    assert observed == [primary]


def _profile(repo, home, name, dist="example", version="1.2.3"):
    skill = repo / ".claude/skills" / name / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(f"---\nversion: {version}\n---\n")
    (repo / ".atm-bd" / name / "roles").mkdir(parents=True)
    env = home / ".local/share/atm-bd/venvs" / (dist + "-" + version)
    (env / "bin").mkdir(parents=True, exist_ok=True)
    (env / "bin/python").touch()
    metadata = env / "lib/python3.11/site-packages" / (dist + "-" + version + ".dist-info")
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
