"""Phase entry points use the environment pinned by the installed skill."""

import subprocess
from types import SimpleNamespace

import pytest
from atm_bd import cli


def phase_repo(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / ".atm-bd").mkdir(parents=True)
    (repo / ".atm-bd/phase-x.toml").write_text(
        'phase = "x"\nteam = "test-team"\nphase-lead = "lead"\nintegration_branch = "main"\n'
        '[plugin]\nprofile = "example"\n'
    )
    skill = repo / ".claude/skills/example/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text('---\nname: example\nversion: "1.2.3"\n---\n')
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    monkeypatch.chdir(repo)
    return repo


@pytest.mark.parametrize("command", ["start", "verify", "stop", "console", "cron", "queues", "plan-export", "cancel"])
def test_phase_commands_preserve_selector_refusal(tmp_path, monkeypatch, capsys, command):
    phase_repo(tmp_path, monkeypatch)
    monkeypatch.setattr(cli.plugins, "registry", dict)
    argv = [command, "--phase", "x"] + (["--reason", "obsolete"] if command == "cancel" else [])
    assert cli.main(argv) == 1
    error = capsys.readouterr().err
    assert "PROFILE_ENVIRONMENT_AMBIGUOUS" in error and "atm-bd install example" in error
    assert "PLUGIN_UNAVAILABLE" not in error


@pytest.mark.parametrize("command", ["start", "verify", "stop", "console", "cron", "queues", "plan-export", "cancel"])
def test_phase_commands_forward_original_arguments_and_exit_code(tmp_path, monkeypatch, command):
    repo = phase_repo(tmp_path, monkeypatch)
    monkeypatch.setattr(cli.plugins, "registry", dict)
    python = tmp_path / "pinned/bin/python"
    seen = []
    monkeypatch.setattr(cli.venvs, "repo_root", lambda *_: repo)  # subprocess.run is stubbed below
    monkeypatch.setattr(cli.venvs, "selected", lambda path, name: (seen.append((path, name)), python)[1])
    monkeypatch.setattr(
        cli.subprocess, "run", lambda args, **kwargs: (seen.append((args, kwargs)), SimpleNamespace(returncode=17))[1]
    )
    argv = [command, "--phase", "x"] + (["--reason", "two words"] if command == "cancel" else [])
    assert cli.main(argv) == 17
    assert seen == [(repo, "example"), ([str(python), "-Im", "atm_bd", *argv], {"check": False})]


def test_verify_with_installed_profile_does_not_select_environment(tmp_path, monkeypatch):
    repo = phase_repo(tmp_path, monkeypatch)
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"example": repo})
    monkeypatch.setattr(cli.venvs, "selected", lambda *_: pytest.fail("selector must not run"))
    seen = []
    monkeypatch.setattr(cli, "verify", lambda name, **kwargs: seen.append((name, kwargs)))
    assert cli.main(["verify", "--phase", "x"]) == 0
    assert seen == [("x", {"cwd": None, "override": False, "argv": [], "plan": None})]
