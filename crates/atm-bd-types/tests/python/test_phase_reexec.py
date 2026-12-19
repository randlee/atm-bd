"""Phase entry points use the environment pinned by the installed skill."""

import json
import os
import subprocess
import sys
import venv
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import cli

pytestmark = pytest.mark.records("REQ-ABD-0081", "ADR-ABD-0001")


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


def test_queues_reexecs_in_environment_with_pinned_profile(tmp_path, monkeypatch, capfd):
    repo = phase_repo(tmp_path, monkeypatch)
    target = Path.home() / ".local/share/atm-bd/venvs/example-1.2.3"
    venv.EnvBuilder(with_pip=False).create(target)
    site = target / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
    source_site = (
        Path(sys.prefix) / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
    )
    for item in source_site.iterdir():
        if not (site / item.name).exists():
            (site / item.name).symlink_to(item, target_is_directory=item.is_dir())
    metadata = site / "example-1.2.3.dist-info"
    metadata.mkdir()
    (metadata / "METADATA").write_text("Metadata-Version: 2.1\nName: example\nVersion: 1.2.3\n")
    (metadata / "entry_points.txt").write_text("[atm_bd.plugins]\nexample = only_pinned:Profile\n")
    (site / "only_pinned.py").write_text(
        "from atm_bd.profile import CoreProfile\nfrom atm_bd_types import Queues\n"
        "class Profile(CoreProfile):\n"
        "    def validate(self, ctx): return []\n"
        "    def queues(self, ctx): return Queues(['pinned-profile'], [], [], [], [])\n"
    )
    (site / "assets").mkdir()
    (site / "assets/profile.toml").write_text('version = "1.2.3"\n')
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    for name in ("atm", "bd"):
        tool = fake_bin / name
        tool.write_text(
            "#!/bin/sh\nif [ \"$1\" = members ]; then printf '{\"members\": []}\\n'; else printf '[]\\n'; fi\n"
        )
        tool.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake_bin}:{os.environ['PATH']}")
    argv = ["queues", "--phase", "x"]
    expected = subprocess.run(
        [str(target / "bin/python"), "-Im", "atm_bd", *argv], cwd=repo, capture_output=True, text=True, check=False
    )
    assert expected.returncode == 0, expected.stderr
    assert cli.main(argv) == 0
    assert json.loads(capfd.readouterr().out) == json.loads(expected.stdout)
    assert json.loads(expected.stdout)["ready"] == ["pinned-profile"]


@pytest.mark.parametrize("command", ["start", "verify", "stop", "console", "cron", "queues", "plan-export", "cancel"])
def test_phase_commands_preserve_selector_refusal(tmp_path, monkeypatch, capsys, command):
    phase_repo(tmp_path, monkeypatch)
    monkeypatch.setattr(cli.plugins, "registry", dict)
    monkeypatch.setattr(
        cli, "queues", lambda *_args, **_kwargs: pytest.fail("must not dispatch after selector failure")
    )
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
