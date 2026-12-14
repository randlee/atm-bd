from email.message import Message
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import venvs
from atm_bd.cron_errors import CommandFailure


def test_release_and_prerelease_versions_have_separate_environments(tmp_path):
    assert venvs.environment("My_Profile", "1.2.3", tmp_path) == tmp_path / ".local/share/atm-bd/venvs/my-profile-1.2.3"
    assert (
        venvs.environment("My_Profile", "1.2.3rc1", tmp_path)
        == tmp_path / ".local/share/atm-bd/dogfood/my-profile-1.2.3rc1"
    )


def test_latest_ignores_prereleases_and_incomplete_environments(tmp_path, monkeypatch):
    monkeypatch.setattr(venvs, "_matches", lambda python, name, version: True)
    for version in ("1.0.0", "1.3.0", "2.0.0rc1"):
        python = venvs.interpreter("thing", version, tmp_path)
        python.parent.mkdir(parents=True)
        python.write_text("")
        (python.parent.parent / ".complete").touch()
    assert venvs.latest_released("thing", tmp_path) == "1.3.0"
    with pytest.raises(CommandFailure, match="PROFILE_VERSION_UNAVAILABLE"):
        venvs.latest_released("missing", tmp_path)


def test_version_read_from_installed_skill_and_homepage_from_metadata(tmp_path):
    skill = tmp_path / ".claude/skills/profile/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text('---\nversion: "1.2.3"\n---\n')
    assert venvs.skill_version(tmp_path, "profile") == "1.2.3"
    metadata = Message()
    metadata["Name"] = "profile-dist"
    metadata["Project-URL"] = "Homepage, https://github.com/example/profile"
    assert venvs.github_repo(SimpleNamespace(metadata=metadata)) == "example/profile"
    del metadata["Project-URL"]
    with pytest.raises(CommandFailure, match="PROFILE_HOMEPAGE_INVALID"):
        venvs.github_repo(SimpleNamespace(metadata=metadata))


def test_named_version_tries_pypi_then_verified_github_wheel(tmp_path, monkeypatch):
    import hashlib
    import subprocess

    monkeypatch.setenv("HOME", str(tmp_path))
    metadata = Message()
    metadata["Name"] = "example"
    metadata["Home-page"] = "https://github.com/org/example"
    dist = SimpleNamespace(metadata=metadata)
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        if args[1:3] == ["-m", "venv"]:
            python = Path(args[3]) / "bin/python"
            python.parent.mkdir(parents=True)
            python.touch()
            return subprocess.CompletedProcess(args, 0)
        if args[0] == "gh":
            directory = Path(args[args.index("--dir") + 1])
            if args[args.index("--pattern") + 1] == "*.whl":
                (directory / "example-1.0rc1-py3-none-any.whl").write_bytes(b"wheel")
            else:
                digest = hashlib.sha256(b"wheel").hexdigest()
                (directory / "checksums.txt").write_text(f"{digest}  example-1.0rc1-py3-none-any.whl\n")
            return subprocess.CompletedProcess(args, 0)
        if "--find-links" not in args:
            return subprocess.CompletedProcess(args, 1)
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(venvs.subprocess, "run", run)
    python = venvs.ensure(dist, "1.0rc1")
    assert python == tmp_path / ".local/share/atm-bd/dogfood/example-1.0rc1/bin/python"
    assert any("example==1.0rc1" in call and "--find-links" not in call for call in calls)
    assert any("--find-links" in call and "example==1.0rc1" in call for call in calls)
    assert (python.parent.parent / ".complete").is_file()


def test_floor_warning_uses_selected_profile_distribution_requirements(tmp_path, monkeypatch):
    import json
    import subprocess

    metadata = Message()
    metadata["Name"] = "profile"
    dist = SimpleNamespace(metadata=metadata)
    monkeypatch.setattr(venvs.runpy, "run_path", lambda path: {"selected": lambda repo, profile: "/venv/bin/python"})
    monkeypatch.setattr(
        venvs.subprocess,
        "run",
        lambda args, **kwargs: subprocess.CompletedProcess(args, 0, json.dumps(["1.0", ["atm-bd>=2.0"]]), ""),
    )
    assert "PROFILE_FLOOR_UNMET" in venvs.floor_warning(tmp_path, "profile", dist)


def test_builtin_profile_entry_point_is_not_duplicated(monkeypatch):
    from atm_bd import plugins

    monkeypatch.setattr(
        plugins,
        "entry_points",
        lambda **kwargs: [SimpleNamespace(name="atm-bd-lite", value="atm_bd_lite:PhaseProfile")],
    )
    profiles = plugins.specs()
    assert list(profiles).count("atm-bd-lite") == 1
    assert profiles["atm-bd-lite"] == "atm_bd_lite:PhaseProfile"


def test_install_refuses_downgrade_before_creating_environment(tmp_path, monkeypatch, capsys):
    from atm_bd import cli

    skill = tmp_path / ".claude/skills/example/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nversion: 2.0\n---\n")
    monkeypatch.setattr(venvs, "distribution", lambda profile: SimpleNamespace(metadata={"Name": "example"}))
    monkeypatch.setattr(venvs, "ensure", lambda *_: pytest.fail("environment must not be created"))
    assert cli.main(["install", "example", "1.9", "--repo", str(tmp_path)]) == 1
    assert "PROFILE_DOWNGRADE" in capsys.readouterr().err


def test_clean_home_installs_from_running_environment(tmp_path, monkeypatch, capsys):
    import sys

    from atm_bd import cli

    home = tmp_path / "home"
    prefix = tmp_path / "running-venv"
    (prefix / "bin").mkdir(parents=True)
    (prefix / "bin/python").touch()
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(sys, "prefix", str(prefix))
    monkeypatch.setattr(
        venvs, "distribution", lambda name: SimpleNamespace(metadata={"Name": "example"}, version="1.2.3")
    )

    def no_released(_name):
        raise CommandFailure("PROFILE_VERSION_UNAVAILABLE: no released environment")

    monkeypatch.setattr(venvs, "latest_released", no_released)
    calls = []
    monkeypatch.setattr(cli, "install", lambda name, path, rest, **kwargs: calls.append((name, path)))
    assert cli.main(["install", "example", "--repo", str(repo)]) == 0
    target = home / ".local/share/atm-bd/venvs/example-1.2.3"
    assert target.is_symlink() and target.resolve() == prefix
    assert calls == [("example", repo)]
    assert "Using running environment" in capsys.readouterr().out


def test_install_reexecs_into_selected_version_environment(tmp_path, monkeypatch):
    """REQ-ABD-0026: re-executing in the selected version must install the profile files."""
    import subprocess
    import sys
    import venv

    from atm_bd import cli

    profile = "atm-bd-lite"
    dist = venvs.distribution(profile)
    version = dist.version
    home = tmp_path / "home"
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setenv("HOME", str(home))
    site_packages = next((Path(sys.prefix) / "lib").glob("python*/site-packages"))
    monkeypatch.setenv("PYTHONPATH", str(site_packages))

    selected = venvs.environment(dist.metadata["Name"], version, home=home)
    venv.EnvBuilder(with_pip=False).create(selected)
    assert selected.resolve() != Path(sys.prefix).resolve()
    assert venvs._matches(selected / "bin/python", dist.metadata["Name"], version)

    calls = []
    run = subprocess.run

    def capture(command, **kwargs):
        if command[1:3] != ["-m", "atm_bd"]:
            return run(command, **kwargs)
        calls.append((command, kwargs))
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(cli.subprocess, "run", capture)
    assert cli.main(["install", profile, "--repo", str(repo)]) == 0
    assert calls == [
        (
            [str(selected / "bin/python"), "-m", "atm_bd", "install", profile, version, "--repo", str(repo)],
            {"check": False},
        )
    ]
    entrypoint = Path(cli.__file__).with_name("__main__.py").read_text(encoding="utf-8")
    assert "from .cli import main" in entrypoint
    assert "raise SystemExit(main())" in entrypoint
