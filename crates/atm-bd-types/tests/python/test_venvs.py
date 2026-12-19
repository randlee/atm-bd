from email.message import Message
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import venvs
from atm_bd.cron_errors import CommandFailure

pytestmark = pytest.mark.records("REQ-ABD-0081")


def test_matches_ignores_python_environment(tmp_path, monkeypatch):
    import subprocess

    monkeypatch.setenv("PYTHONPATH", "/stale/site-packages")
    calls = []

    def run(command, **kwargs):
        calls.append((command, kwargs))
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(venvs.subprocess, "run", run)
    python = tmp_path / "bin/python"
    assert venvs._matches(python, "hexide-bd", "0.1.15")
    assert len(calls) == 1
    assert "-Ic" in calls[0][0]
    assert "env" not in calls[0][1]


def test_matches_ignores_stale_egg_info_in_working_directory(tmp_path, monkeypatch):
    import sys
    import venv

    monkeypatch.chdir(tmp_path)
    stale = tmp_path / "atm_bd.egg-info"
    stale.mkdir()
    (stale / "PKG-INFO").write_text("Metadata-Version: 2.1\nName: atm-bd\nVersion: 0.0.1\n")

    environment = tmp_path / "managed-venv"
    venv.EnvBuilder(with_pip=False).create(environment)
    site_packages = environment / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
    dist_info = site_packages / "atm_bd-1.2.3.dist-info"
    dist_info.mkdir()
    (dist_info / "METADATA").write_text("Metadata-Version: 2.1\nName: atm-bd\nVersion: 1.2.3\n")

    assert venvs._matches(environment / "bin/python", "atm-bd", "1.2.3")


def test_release_and_prerelease_versions_have_separate_environments(tmp_path):
    assert venvs.environment("My_Profile", "1.2.3", tmp_path) == tmp_path / ".local/share/atm-bd/venvs/my-profile-1.2.3"
    assert (
        venvs.environment("My_Profile", "1.2.3rc1", tmp_path)
        == tmp_path / ".local/share/atm-bd/dogfood/my-profile-1.2.3rc1"
    )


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
            if args[-1] == "v1.0rc1":
                return subprocess.CompletedProcess(args, 1)
            if "*.whl" in args:
                (directory / "example-1.0rc1-py3-none-any.whl").write_bytes(b"wheel")
            if "checksums.txt" in args:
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
    assert [call[-1] for call in calls if call[0] == "gh"] == ["v1.0rc1", "prerelease/v1.0rc1"]


def test_floor_warning_uses_selected_profile_distribution_requirements(tmp_path, monkeypatch):
    import json
    import subprocess

    metadata = Message()
    metadata["Name"] = "profile"
    dist = SimpleNamespace(metadata=metadata)
    monkeypatch.setattr(venvs, "selected", lambda repo, profile: "/venv/bin/python")
    commands = []

    def run(args, **kwargs):
        commands.append(args)
        return subprocess.CompletedProcess(args, 0, json.dumps(["1.0", ["atm-bd>=2.0"]]), "")

    monkeypatch.setattr(venvs.subprocess, "run", run)
    assert "PROFILE_FLOOR_UNMET" in venvs.floor_warning(tmp_path, "profile", dist)
    assert commands[0][1] == "-Ic"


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


def test_install_unversioned_skill_records_baseline(tmp_path, monkeypatch):
    import runpy
    import sys

    from atm_bd import cli
    from conftest import install_sc_gh_stack

    skill = tmp_path / ".claude/skills/atm-bd-lite/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nname: atm-bd-lite\n---\n")
    install_sc_gh_stack(tmp_path)
    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda _repo: "test")
    monkeypatch.setattr(venvs, "ensure", lambda *_args, **_kwargs: Path(sys.prefix) / "bin/python")
    with pytest.raises(CommandFailure, match="PROFILE_VERSION_INVALID: .* has no version"):
        venvs.skill_version(tmp_path, "atm-bd-lite")
    helper = Path(cli.__file__).parent / "skills/atm-beads/scripts/profile-python.py"
    with pytest.raises(ValueError, match="PROFILE_VERSION_INVALID: .* needs a version"):
        runpy.run_path(str(helper))["selected"](tmp_path, "atm-bd-lite")
    with pytest.raises(CommandFailure, match="PROFILE_VERSION_INVALID: .* has no version"):
        cli._runtime_route_root("atm-bd-lite", tmp_path)
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    assert venvs.skill_version(tmp_path, "atm-bd-lite") == venvs.distribution("atm-bd-lite").version


def test_clean_home_installs_into_real_environment(tmp_path, monkeypatch):
    import subprocess
    import sys

    from atm_bd import cli

    home = tmp_path / "home"
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(
        venvs, "distribution", lambda name: SimpleNamespace(metadata={"Name": "example"}, version="1.2.3")
    )
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        if args[1:3] == ["-m", "venv"]:
            (Path(args[3]) / "bin").mkdir(parents=True)
            (Path(args[3]) / "bin/python").touch()
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(venvs.subprocess, "run", run)
    assert cli.main(["install", "example", "--repo", str(repo)]) == 0
    target = home / ".local/share/atm-bd/venvs/example-1.2.3"
    assert target.is_dir() and not target.is_symlink()
    assert calls[0] == [sys.executable, "-m", "venv", str(target)]
    assert calls[-1][0] == str(target / "bin/python") and "-Im" in calls[-1]


def test_install_reexecs_isolated_with_stale_egg_info_in_working_directory(tmp_path, monkeypatch):
    """REQ-ABD-0026: re-exec uses the selected distribution despite cwd metadata shadowing."""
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

    selected = venvs.environment(dist.metadata["Name"], version, home=home)
    venv.EnvBuilder(with_pip=False).create(selected)
    site_packages = selected / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
    dist_info = site_packages / f"{dist.metadata['Name'].replace('-', '_')}-{version}.dist-info"
    dist_info.mkdir()
    (dist_info / "METADATA").write_text(
        f"Metadata-Version: 2.1\nName: {dist.metadata['Name']}\nVersion: {version}\n", encoding="utf-8"
    )
    package = site_packages / "atm_bd"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "__main__.py").write_text(
        "import importlib.metadata as metadata, pathlib, sys\n"
        "repo = pathlib.Path(sys.argv[sys.argv.index('--repo') + 1])\n"
        "(repo / 'reexec-version.txt').write_text(metadata.version('atm-bd'))\n"
    )
    stale = tmp_path / "atm_bd.egg-info"
    stale.mkdir()
    (stale / "PKG-INFO").write_text("Metadata-Version: 2.1\nName: atm-bd\nVersion: 0.0.1\n")
    monkeypatch.chdir(tmp_path)
    assert selected.resolve() != Path(sys.prefix).resolve()
    assert venvs._matches(selected / "bin/python", dist.metadata["Name"], version)
    monkeypatch.setattr(cli.venvs, "ensure", lambda *_args, **_kwargs: selected / "bin/python")

    calls = []
    run = subprocess.run

    def capture(command, **kwargs):
        calls.append((command, kwargs))
        return run(command, **kwargs)

    monkeypatch.setattr(cli.subprocess, "run", capture)
    assert cli.main(["install", profile, version, "--repo", str(repo)]) == 0
    assert calls == [
        (
            [str(selected / "bin/python"), "-Im", "atm_bd", "install", profile, version, "--repo", str(repo)],
            {"check": False},
        )
    ]
    assert (repo / "reexec-version.txt").read_text() == version
    entrypoint = Path(cli.__file__).with_name("__main__.py").read_text(encoding="utf-8")
    assert "from .cli import main" in entrypoint
    assert "raise SystemExit(main())" in entrypoint


def test_default_install_uses_running_version_with_older_environment_present(tmp_path, monkeypatch):
    """A pre-existing older environment must not select the install version."""
    import subprocess
    import sys
    import tomllib

    from atm_bd import cli
    from conftest import install_sc_gh_stack

    home = tmp_path / "home"
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda _repo: "test")
    monkeypatch.setattr("atm_bd.session_start.install.install", lambda *_args, **_kwargs: None)
    install_sc_gh_stack(repo)
    old_python = home / ".local/share/atm-bd/venvs/atm-bd-0.0.1/bin/python"
    old_python.parent.mkdir(parents=True)
    old_python.write_text("#!/bin/sh\nexit 0\n")
    old_python.chmod(0o755)
    running = venvs.distribution("atm-bd-lite").version
    target = venvs.environment("atm-bd", running)
    calls = []
    original_run = subprocess.run

    def run(args, **kwargs):
        calls.append(args)
        if args[1:3] == ["-m", "venv"]:
            assert Path(args[3]) == target
            (target / "bin").mkdir(parents=True)
            (target / "bin/python").touch()
        elif "pip" in args or "-Ic" in args:
            pass
        elif args[1:3] == ["-Im", "atm_bd"]:
            with monkeypatch.context() as context:
                context.setattr(sys, "prefix", str(target))
                return subprocess.CompletedProcess(args, cli.main(args[3:]))
        else:
            return original_run(args, **kwargs)
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(venvs.subprocess, "run", run)
    assert cli.main(["install", "atm-bd-lite", "--repo", str(repo)]) == 0
    assert target.is_dir() and not target.is_symlink()
    assert any(args[1:3] == ["-m", "venv"] for args in calls)
    record = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())
    assert record["atm-bd"]["version"] == running
    assert record["atm-bd"]["plugins"]["atm-bd-lite"]["version"] == running


def test_failed_install_removes_partial_environment(tmp_path, monkeypatch):
    import subprocess

    metadata = Message()
    metadata["Name"] = "example"
    metadata["Home-page"] = "https://github.com/org/example"
    dist = SimpleNamespace(metadata=metadata)
    monkeypatch.setenv("HOME", str(tmp_path))

    def run(args, **kwargs):
        if args[1:3] == ["-m", "venv"]:
            (Path(args[3]) / "bin").mkdir(parents=True)
        return subprocess.CompletedProcess(args, 1 if args[0] == "gh" or "pip" in args else 0)

    monkeypatch.setattr(venvs.subprocess, "run", run)
    with pytest.raises(CommandFailure, match="PROFILE_VERSION_UNAVAILABLE.*atm-bd install"):
        venvs.ensure(dist, "1.0rc1")
    assert not venvs.environment("example", "1.0rc1").exists()


def test_invalid_release_checksum_removes_partial_environment(tmp_path, monkeypatch):
    import subprocess

    metadata = Message()
    metadata["Name"] = "example"
    metadata["Home-page"] = "https://github.com/org/example"
    dist = SimpleNamespace(metadata=metadata)
    monkeypatch.setenv("HOME", str(tmp_path))

    def run(args, **kwargs):
        if args[1:3] == ["-m", "venv"]:
            (Path(args[3]) / "bin").mkdir(parents=True)
        elif args[0] == "gh":
            directory = Path(args[args.index("--dir") + 1])
            (directory / "example-1.0rc1-py3-none-any.whl").write_bytes(b"wheel")
            (directory / "checksums.txt").write_text("wrong  example-1.0rc1-py3-none-any.whl\n")
        return subprocess.CompletedProcess(args, 1 if "pip" in args else 0)

    monkeypatch.setattr(venvs.subprocess, "run", run)
    with pytest.raises(CommandFailure, match="PROFILE_WHEEL_INVALID"):
        venvs.ensure(dist, "1.0rc1")
    assert not venvs.environment("example", "1.0rc1").exists()


def test_old_shared_environment_link_is_replaced(tmp_path, monkeypatch):
    import subprocess

    monkeypatch.setenv("HOME", str(tmp_path))
    target = venvs.environment("example", "1.2.3")
    target.parent.mkdir(parents=True)
    shared = tmp_path / "shared"
    shared.mkdir()
    (shared / "keep").write_text("shared data")
    target.symlink_to(shared, target_is_directory=True)
    metadata = Message()
    metadata["Name"] = "example"

    def run(args, **kwargs):
        if args[1:3] == ["-m", "venv"]:
            (Path(args[3]) / "bin").mkdir(parents=True)
            (Path(args[3]) / "bin/python").touch()
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(venvs.subprocess, "run", run)
    assert venvs.ensure(SimpleNamespace(metadata=metadata), "1.2.3") == target / "bin/python"
    assert target.is_dir() and not target.is_symlink()
    assert (shared / "keep").read_text() == "shared data"


def test_running_version_installs_local_wheel_and_profile_source(tmp_path, monkeypatch):
    import subprocess

    monkeypatch.setenv("HOME", str(tmp_path))
    metadata = Message()
    metadata["Name"] = "example"
    dist = SimpleNamespace(metadata=metadata, version="1.0rc1")
    target = venvs.environment("example", "1.0rc1")
    wheel = tmp_path / "atm_bd-1.0-py3-none-any.whl"
    pyproject = tmp_path / "source/pyproject.toml"
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        if args[1:3] == ["-m", "venv"]:
            (target / "bin").mkdir(parents=True)
            (target / "bin/python").touch()
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(venvs.subprocess, "run", run)
    monkeypatch.setattr(venvs.shutil, "copytree", lambda *_args, **_kwargs: pytest.fail("no copytree"))
    assert venvs.ensure(dist, "1.0rc1", wheel=wheel, pyproject=pyproject) == target / "bin/python"
    assert target.is_dir() and not target.is_symlink()
    assert calls[0][1:3] == ["-m", "venv"]
    assert calls[1][1:4] == ["-m", "pip", "install"]
    assert str(wheel) in calls[1] and str(pyproject.parent) in calls[1]
    assert all(args[0] != "gh" for args in calls)


def test_failed_local_install_removes_partial_directory(tmp_path, monkeypatch):
    import subprocess

    monkeypatch.setenv("HOME", str(tmp_path))
    metadata = Message()
    metadata["Name"] = "example"
    dist = SimpleNamespace(metadata=metadata, version="1.0")
    target = venvs.environment("example", "1.0")

    def run(args, **kwargs):
        if args[1:3] == ["-m", "venv"]:
            (target / "bin").mkdir(parents=True)
            return subprocess.CompletedProcess(args, 0)
        raise subprocess.CalledProcessError(1, args)

    monkeypatch.setattr(venvs.subprocess, "run", run)
    with pytest.raises(CommandFailure, match="PROFILE_VERSION_UNAVAILABLE.*uv build"):
        venvs.ensure(dist, "1.0", wheel=tmp_path / "missing.whl")
    assert not target.exists()


def test_failed_environment_build_leaves_existing_pin_unchanged(tmp_path, monkeypatch, capsys):
    from atm_bd import cli

    skill = tmp_path / ".claude/skills/example/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_bytes(b"---\nversion: 1.0\n---\nold skill\n")
    record = tmp_path / ".atm-bd/installed.toml"
    record.parent.mkdir(parents=True)
    record.write_bytes(b'[atm-bd]\nversion = "1.0"\n')
    before = (skill.read_bytes(), record.read_bytes())
    monkeypatch.setattr(
        venvs, "distribution", lambda _profile: SimpleNamespace(metadata={"Name": "example"}, version="2.0")
    )

    def fail(*_args, **_kwargs):
        raise CommandFailure("PROFILE_VERSION_UNAVAILABLE: controlled failure; retry atm-bd install example 2.0")

    monkeypatch.setattr(venvs, "ensure", fail)
    assert cli.main(["install", "example", "2.0", "--repo", str(tmp_path)]) == 1
    assert "PROFILE_VERSION_UNAVAILABLE" in capsys.readouterr().err
    assert (skill.read_bytes(), record.read_bytes()) == before


@pytest.mark.parametrize("use_wheel", [False, True])
def test_install_updates_stale_atm_bd_in_reused_profile_env(tmp_path, monkeypatch, use_wheel):
    import importlib.metadata
    import subprocess
    import sys
    import tomllib

    from atm_bd import cli

    running = importlib.metadata.version("atm-bd")
    repo = tmp_path / "repo"
    skill = repo / ".claude/skills/example/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nname: example\n---\n")
    root = tmp_path / "profile"
    root.mkdir()
    (root / "profile.toml").write_text('version = "1.2.3"\n')
    target = venvs.environment("example", "1.2.3")
    python = target / "bin/python"
    python.parent.mkdir(parents=True)
    python.touch()
    wheel = tmp_path / "atm_bd-current.whl"
    wheel.touch()
    state = {"atm-bd": "0.0.1", "pip": False}
    calls = []

    class Profile:
        def install(self, ctx):
            skill.write_text('---\nname: example\nversion: "1.2.3"\n---\n')
            return []

    monkeypatch.setattr(venvs, "distribution", lambda _: SimpleNamespace(metadata={"Name": "example"}, version="1.2.3"))
    monkeypatch.setattr(cli.plugins, "resolve", lambda *_: Profile())
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"example": root})
    monkeypatch.setattr(cli.plugins, "install_shared_assets", lambda *_: None)
    monkeypatch.setattr(cli, "_write_install_report", lambda *_: None)
    monkeypatch.setattr(cli.repo_config, "_prefix", lambda _: None)
    monkeypatch.setattr(venvs, "_matches", lambda _python, name, ver: name == "example" or state["atm-bd"] == ver)

    def run(args, **kwargs):
        calls.append(args)
        if args[1:] == ["-m", "ensurepip"]:
            assert kwargs["check"] is False
            state["pip"] = True
            return subprocess.CompletedProcess(args, 0)
        if args[1:4] == ["-m", "pip", "install"]:
            assert kwargs["check"] is False
            assert state["pip"]
            state["atm-bd"] = running
            return subprocess.CompletedProcess(args, 0)
        assert args[1:3] == ["-Im", "atm_bd"]
        with monkeypatch.context() as context:
            context.setattr(sys, "prefix", str(target))
            return subprocess.CompletedProcess(args, cli.main(args[3:]))

    monkeypatch.setattr(venvs.subprocess, "run", run)
    argv = ["install", "example", "--repo", str(repo)] + (["--wheel", str(wheel)] if use_wheel else [])
    assert cli.main(argv) == 0
    assert calls[0] == [str(python), "-m", "ensurepip"]
    assert calls[1] == [str(python), "-m", "pip", "install", str(wheel) if use_wheel else f"atm-bd=={running}"]
    assert state["atm-bd"] == running
    assert venvs.skill_version(repo, "example") == "1.2.3"
    assert tomllib.loads((repo / ".atm-bd/installed.toml").read_text())["atm-bd"]["version"] == running


def test_ensure_reuses_real_env_after_installing_running_atm_bd_wheel(tmp_path):
    import importlib.metadata
    import subprocess
    import sys
    import venv
    import zipfile

    running = importlib.metadata.version("atm-bd")
    target = venvs.environment("example", "1.2.3")
    venv.EnvBuilder(with_pip=True).create(target)
    python = target / "bin/python"
    site = target / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
    profile = site / "example-1.2.3.dist-info"
    profile.mkdir()
    (profile / "METADATA").write_text("Metadata-Version: 2.1\nName: example\nVersion: 1.2.3\n")

    def wheel(version):
        path = tmp_path / f"atm_bd-{version}-py3-none-any.whl"
        info = f"atm_bd-{version}.dist-info"
        files = {
            "atm_bd/__init__.py": "",
            f"{info}/METADATA": f"Metadata-Version: 2.1\nName: atm-bd\nVersion: {version}\n",
            f"{info}/WHEEL": "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        }
        files[f"{info}/RECORD"] = "".join(f"{name},,\n" for name in [*files, f"{info}/RECORD"])
        with zipfile.ZipFile(path, "w") as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        return path

    subprocess.run([str(python), "-m", "pip", "install", "--no-index", "--no-deps", str(wheel("0.0.1"))], check=True)
    assert venvs._matches(python, "atm-bd", "0.0.1")
    assert venvs.ensure(SimpleNamespace(metadata={"Name": "example"}), "1.2.3", wheel=wheel(running)) == python
    assert venvs._matches(python, "atm-bd", running)
    assert venvs._matches(python, "example", "1.2.3")


def test_failed_update_preserves_existing_environment(tmp_path, monkeypatch):
    import subprocess

    target = venvs.environment("example", "1.2.3")
    python = target / "bin/python"
    python.parent.mkdir(parents=True)
    python.write_text("existing environment")
    monkeypatch.setattr(venvs, "_matches", lambda _python, name, _version: name == "example")

    def fail(args, **_kwargs):
        return subprocess.CompletedProcess(args, 1)

    monkeypatch.setattr(venvs.subprocess, "run", fail)
    with pytest.raises(
        CommandFailure,
        match=r"PROFILE_VERSION_UNAVAILABLE:.*pass the atm-bd wheel with --wheel <atm_bd-\*\.whl> \(from the release assets or uv build\), then retry atm-bd install <profile> 1.2.3",
    ):
        venvs.ensure(SimpleNamespace(metadata={"Name": "example"}), "1.2.3")
    assert python.read_text() == "existing environment"
