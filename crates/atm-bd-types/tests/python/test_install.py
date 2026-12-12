import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import cli, plugins
from atm_bd.profile import CoreProfile
from conftest import install_sc_gh_stack


def test_sc_compose_dropins_register_engine_and_installed_profiles(tmp_path: Path, monkeypatch) -> None:
    site_packages = tmp_path / "site-packages"
    profiles = {
        "atm-bd-lite": site_packages / "atm_bd_lite/assets",
        "hexide-bd-lite": site_packages / "hexide_bd_lite/assets",
    }
    monkeypatch.setattr(plugins, "registry", lambda: profiles)
    home = tmp_path / "home"
    user_config = home / ".sc/sc-compose.toml"
    user_config.parent.mkdir(parents=True)
    user_config.write_text("user = true\n", encoding="utf-8")

    plugins.write_sc_compose_dropins(home)

    directory = home / ".sc/sc-compose.d"
    assert sorted(path.name for path in directory.glob("*.toml")) == [
        "atm-bd-lite.toml",
        "atm-bd.toml",
        "hexide-bd-lite.toml",
    ]
    roots = {"atm-bd": Path(plugins.__file__).resolve().parent, **profiles}
    for name, root in roots.items():
        config = tomllib.loads((directory / f"{name}.toml").read_text(encoding="utf-8"))
        assert config == {"allowed_roots": {name: str(root.resolve())}}
        assert config["allowed_roots"][name] != str(site_packages.resolve())
    assert user_config.read_text(encoding="utf-8") == "user = true\n"


def _shared_path(path: str) -> bool:
    return path.startswith(("skills/atm-beads/", "skills/plan-hardening/")) or path in {
        "agents/plan-scope-reviewer.md",
        "agents/critical-plan-reviewer.md",
        "agents/ceremony-qa.md",
    }


def _install_with_shared(name, repo, **kwargs):
    plugins.install(name, repo, **kwargs)
    plugins.install_shared_assets(repo, name)


def test_install_copies_local_plugin_assets(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda _repo: "test")
    source = tmp_path / "plugin"
    (source / "skills" / "example").mkdir(parents=True)
    (source / "skills" / "example" / "SKILL.md").write_text("skill", encoding="utf-8")
    (source / "profile.toml").write_text('version = "1.0"\n')
    for folder in ("diagrams", "tests"):
        (source / "skills" / "example" / folder).mkdir()
        (source / "skills" / "example" / folder / "excluded.txt").write_text("excluded")
    (source / "agents").mkdir()
    (source / "agents" / "example.md").write_text("agent", encoding="utf-8")
    (source / "references").mkdir()
    (source / "references" / "guide.md").write_text("guide", encoding="utf-8")
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".atm-bd").mkdir()
    (repo / ".atm-bd/installed.toml").write_text(
        '[extension]\nversion = "1.0"\n[atm-bd]\npython = "/old/machine/python"\n', encoding="utf-8"
    )
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    dist = SimpleNamespace(metadata={"Name": "example-dist"}, version="1.2.3")
    monkeypatch.setattr(plugins, "entry_points", lambda **_kwargs: [SimpleNamespace(name="example", dist=dist)])
    monkeypatch.setattr(plugins, "resolve", lambda _name: CoreProfile())
    monkeypatch.setattr(plugins, "__version__", "0.22.0")
    monkeypatch.setattr("atm_bd.__version__", "0.22.0")

    copies = []
    copy_file = plugins._copy_file

    def record_copy(source, destination, *args):
        copies.append((Path(source), Path(destination)))
        return copy_file(source, destination, *args)

    monkeypatch.setattr(plugins, "_copy_file", record_copy)
    monkeypatch.setattr("atm_bd.session_start.install.install", lambda *_args, **_kwargs: None)
    assert cli.main(["install", "example", "--repo", str(repo)]) == 0
    kit_root = Path(plugins.__file__).parent
    shared = [destination for source, destination in copies if source.is_relative_to(kit_root)]
    assert shared and len(shared) == len(set(shared))
    shared_manifest = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())["atm-bd"]["shared"]
    manifest = shared_manifest["files"]
    assert shared_manifest["origin"] == "atm-bd@0.22.0"
    assert len(manifest) == len(set(manifest))
    assert all(path.relative_to(repo / path.relative_to(repo).parts[0]).as_posix() in manifest for path in shared)
    assert all(path.relative_to(repo).as_posix() in shared_manifest["sha256"] for path in shared)
    assert (repo / ".claude/skills/example/SKILL.md").read_text() == "skill"
    for harness in plugins.HARNESS_DIRS:
        assert (repo / harness / "skills/atm-beads/SKILL.md").is_file()
        assert (repo / harness / "skills/atm-beads/resources/planning.md").is_file()
        assert (repo / harness / "skills/atm-beads/templates/pr-create.md.j2").read_bytes() == (
            plugins.SHARED_TEMPLATES / "pr-create.md.j2"
        ).read_bytes()
    for harness in plugins.HARNESS_DIRS:
        assert not (repo / harness / "skills/example/diagrams").exists()
        assert not (repo / harness / "skills/example/tests").exists()
    assert (repo / ".claude/agents/example.md").read_text() == "agent"
    assert (repo / ".claude/references/guide.md").read_text() == "guide"
    assert not (repo / ".atm-bd/install-records.json").exists()
    install_report = repo / "site/reports" / cli._reports_version() / "example/install.html"
    assert install_report.is_file() and 'report-status" content="pass' in install_report.read_text()
    assert '[extension]\nversion = "1.0"' in (repo / ".atm-bd/installed.toml").read_text()
    assert "python =" not in (repo / ".atm-bd/installed.toml").read_text()
    assert (repo / ".atm-bd/python").read_text().strip() == str(Path(sys.executable).absolute())
    cli._check_installed_version(repo, override=False)


def test_lite_refuses_without_sc_gh_stack_and_names_the_install(tmp_path: Path, monkeypatch, capsys) -> None:
    """abd-p7i: no fallback copy; install and verify refuse with PLUGIN_UNAVAILABLE and synaptic-canvas's command."""
    from types import SimpleNamespace

    import atm_bd_lite
    from atm_bd.profile import context

    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda _repo: "test")
    monkeypatch.setattr("atm_bd.session_start.install.install", lambda *_args, **_kwargs: None)
    (tmp_path / ".claude/skills/sc-gh-stack").mkdir(parents=True)
    (tmp_path / ".claude/skills/sc-gh-stack/SKILL.md").write_text("x", encoding="utf-8")
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 1
    remedy = f"`python3 tools/sc-install.py install sc-gh-stack --dest {tmp_path / '.claude'}`"
    missing = tmp_path / ".claude/skills/sc-gh-stack-view/SKILL.md"
    assert capsys.readouterr().err == (
        f"PLUGIN_UNAVAILABLE: plugin=atm-bd-lite, reason=missing {missing}. Remedy: in a clone of "
        f"https://github.com/randlee/synaptic-canvas run {remedy}, then retry.\n"
    )
    assert not (tmp_path / ".claude/skills/atm-bd-lite").exists()
    config = SimpleNamespace(phase="p", team="team", phase_lead="lead", plugin=SimpleNamespace(profile="atm-bd-lite"))
    loaded = cli._Loaded(config, atm_bd_lite.PhaseProfile(), context("atm-bd-lite", tmp_path))
    monkeypatch.setattr(cli, "_load", lambda *_args, **_kwargs: loaded)
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli, "_check_installed_version", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(cli, "_validate_beads", lambda *_: None)
    monkeypatch.setattr(cli.phase, "_raw", lambda *_: {})
    with pytest.raises(cli.CommandFailure, match=f"PLUGIN_UNAVAILABLE.*{re.escape(remedy)}"):
        cli.verify("p", cwd=tmp_path)


def test_unknown_plugin_fails(tmp_path: Path, capsys) -> None:
    assert cli.main(["install", "missing", "--repo", str(tmp_path)]) == 1
    assert "`atm-bd install missing`" in capsys.readouterr().err


def test_install_bundled_lite(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda _repo: "test")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("ATM_HOME", str(tmp_path / "atm-home"))
    monkeypatch.setattr("atm_bd.session_start.install.install", lambda *_args, **_kwargs: None)
    install_sc_gh_stack(tmp_path)
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    dropins = Path.home() / ".sc/sc-compose.d"
    assert tomllib.loads((dropins / "atm-bd.toml").read_text())["allowed_roots"]["atm-bd"] == str(
        Path(plugins.__file__).resolve().parent
    )
    assert tomllib.loads((dropins / "atm-bd-lite.toml").read_text())["allowed_roots"]["atm-bd-lite"] == str(
        plugins.registry()["atm-bd-lite"].resolve()
    )
    assert cli.main(["lint", "--profile", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    assert (tmp_path / ".claude/skills/atm-bd-lite/SKILL.md").is_file()
    assert (tmp_path / ".claude/skills/atm-bd-lite/profile.toml").is_file()
    assert (tmp_path / ".claude/skills/atm-bd-lite/scripts/atm_bd_bootstrap.py").is_file()
    for formula in ("sprint-group", "phase-end", "finding-group"):  # paths named in roles/lead.md and triage templates
        assert (tmp_path / f".claude/skills/atm-bd-lite/formulas/{formula}.formula.toml.j2").is_file()
    assert not (tmp_path / ".beads/formulas").exists()
    for harness in plugins.HARNESS_DIRS:  # shared kit templates install under the profile skill (abd-1g8)
        assert (tmp_path / harness / "skills/atm-beads/templates/pr-create.md.j2").is_file()
    role_names = {path.name for path in plugins.role_files("atm-bd-lite").values()}
    assert role_names == {"lead.md", "dev.md", "quality-mgr.atm-bd.md"}
    record = tomllib.loads((tmp_path / ".atm-bd/installed.toml").read_text())
    plugin = record["atm-bd"]["plugins"]["atm-bd-lite"]
    role_paths = {f"roles/{path.name}" for path in plugins.role_files("atm-bd-lite").values()}
    assert role_paths <= set(plugin["files"])
    assert set(plugin["sha256"]) == {
        f"{harness}/{path}" for harness in plugins.HARNESS_DIRS for path in plugin["files"]
    }
    for source in plugins.role_files("atm-bd-lite").values():
        for harness in plugins.HARNESS_DIRS:
            installed = tmp_path / harness / "roles" / source.name
            assert installed.read_bytes() == source.read_bytes()
            assert plugin["sha256"][installed.relative_to(tmp_path).as_posix()] == plugins._sha256(installed)
    written = [path for path in tmp_path.rglob("*") if path.is_file()]
    assert all(
        not path.name in role_names or (path.parent.name == "roles" and path.parent.parent.name in plugins.HARNESS_DIRS)
        for path in written
    )
    assert not [path for path in written if path.name.endswith("-role.md")]
    assert not (tmp_path / ".atm-bd-lite").exists() and not (tmp_path / ".atm-bd/base").exists()
    assert not [path for path in tmp_path.rglob("roles") if path.is_dir() and not any(path.iterdir())]
    roles_toml = Path(plugins.registry()["atm-bd-lite"]) / "roles.toml"  # REQ-ABD-0046: assets/roles.toml exactly
    assert roles_toml.is_file() and roles_toml.parent.name == "assets"
    templates = tmp_path / ".claude/skills/atm-bd-lite/templates"
    template_paths = {
        value
        for source in templates.rglob("*")
        if source.is_file()
        for value in re.findall(
            r"--template\s+['\"]?([^'\"\s]+)",
            source.read_text(encoding="utf-8"),
        )
    }
    assert template_paths
    assert all((tmp_path / path).is_file() for path in template_paths)
    assert "python" not in record["atm-bd"]
    assert (tmp_path / ".atm-bd/python").read_text().strip() == str(Path(sys.executable).absolute())
    assert (tmp_path / "site/reports" / cli._reports_version() / "atm-bd-lite/install.html").is_file()
    assert not (tmp_path / ".atm-bd/install-records.json").exists()


def _run_registered_entry(
    tmp_path: Path, module: str, input_text: str, python: Path | None = None
) -> subprocess.CompletedProcess[str]:
    import os
    import subprocess
    import venv

    repo = tmp_path / module
    scripts = repo / ".claude/skills/atm-bd-lite/scripts"
    scripts.mkdir(parents=True)
    source_dir = Path(__file__).resolve().parents[4] / "plugins/atm-bd-lite/scripts"
    entry = source_dir / module
    target = scripts / module
    target.write_bytes(entry.read_bytes())
    for source in source_dir.glob("*.py"):
        (scripts / source.name).write_bytes(source.read_bytes())
    (scripts.parent / "SKILL.md").write_text(f"---\nversion: {plugins.__version__}\n---\n")
    (repo / ".atm-bd").mkdir()
    (repo / ".atm-bd/installed.toml").write_text('[atm-bd]\nversion = "0.23.0"\n', encoding="utf-8")
    (repo / ".atm-bd/python").write_text(f"{Path(sys.executable).absolute()}\n", encoding="utf-8")
    if python is None:
        bare = tmp_path / f"bare-{module}"
        venv.EnvBuilder(with_pip=False, system_site_packages=False).create(bare)
        invoker = bare / ("Scripts/python.exe" if os.name == "nt" else "bin/python3")
        command = [invoker.name, str(target)]
        path = os.pathsep.join((str(invoker.parent), os.defpath))
    else:
        command = [str(python), str(target)]
        path = os.defpath
    env = {"PATH": path, "HOME": os.environ.get("HOME", str(tmp_path))}
    env.update({"ATM_TEAM": "team", "ATM_PHASE": "phase"})
    return subprocess.run(
        command,
        check=False,
        cwd=repo,
        env=env,
        input=input_text,
        text=True,
        capture_output=True,
    )


def test_registered_lite_entries_reexec_from_atm_python3_environment(tmp_path: Path) -> None:

    cases = {
        "atm-bd-task-assign-hook.py": json.dumps({"hook": "task.assign", "phase": "lite"}),
        "atm-bd-task-start-hook.py": json.dumps({"hook": "task.start", "phase": "lite"}),
        "atm-bd-task-hook.py": "{}",
        "atm-bd-cron.py": json.dumps({"hook": "cron.tick", "phase": "lite"}),
    }
    for module, input_text in cases.items():
        result = _run_registered_entry(tmp_path, module, input_text)
        assert result.returncode == 0, f"{module}: {result.stderr}"
        assert "ModuleNotFoundError" not in result.stderr, f"{module}: {result.stderr}"


def test_bootstrap_parses_as_python_38() -> None:
    import ast

    source = Path(__file__).resolve().parents[4] / "plugins/atm-bd-lite/scripts/atm_bd_bootstrap.py"
    ast.parse(source.read_text(encoding="utf-8"), filename=str(source), feature_version=(3, 8))


def test_registered_lite_entries_work_with_system_python_before_311(tmp_path: Path) -> None:
    system_python = Path("/usr/bin/python3")
    if not system_python.is_file():
        pytest.skip("system Python is unavailable")
    version = subprocess.run(
        [str(system_python), "-c", "import sys; print('%s.%s' % sys.version_info[:2])"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    major, minor = (int(part) for part in version.split("."))
    if (major, minor) >= (3, 11):
        pytest.skip("system Python is 3.11 or newer")
    cases = {
        "atm-bd-task-assign-hook.py": '{"hook":"task.assign","phase":"lite"}',
        "atm-bd-task-start-hook.py": '{"hook":"task.start","phase":"lite"}',
        "atm-bd-task-hook.py": "{}",
        "atm-bd-cron.py": '{"hook":"cron.tick","phase":"lite"}',
    }
    for module, input_text in cases.items():
        result = _run_registered_entry(tmp_path, module, input_text, python=system_python)
        assert result.returncode == 0, f"{module}: {result.stderr}"
        assert "ModuleNotFoundError" not in result.stderr, f"{module}: {result.stderr}"


def test_missing_interpreter_hook_is_not_applicable_and_cron_refuses(tmp_path: Path) -> None:
    import os
    import subprocess
    import venv

    source = Path(__file__).resolve().parents[4] / "plugins/atm-bd-lite/scripts/atm-bd-cron.py"
    hook = "atm-bd-task-assign-hook.py"
    for module, hook_mode in ((hook, True), ("atm-bd-cron.py", False)):
        repo = tmp_path / module
        scripts = repo / ".claude/skills/atm-bd-lite/scripts"
        scripts.mkdir(parents=True)
        target = scripts / module
        target.write_bytes((source.parent / module).read_bytes())
        for script in source.parent.glob("*.py"):
            (scripts / script.name).write_bytes(script.read_bytes())
        (repo / ".atm-bd").mkdir()
        (repo / ".atm-bd/installed.toml").write_text('[atm-bd]\nversion = "0.23.0"\n', encoding="utf-8")
        (repo / ".atm-bd/python").write_text("/missing/python\n", encoding="utf-8")
        bare = tmp_path / f"bare-{module}"
        venv.EnvBuilder(with_pip=False).create(bare)
        invoker = bare / ("Scripts/python.exe" if os.name == "nt" else "bin/python3")
        env = {
            "PATH": os.pathsep.join((str(invoker.parent), os.defpath)),
            "HOME": os.environ.get("HOME", str(tmp_path)),
        }
        result = subprocess.run(
            [invoker.name, str(target)], check=False, cwd=repo, env=env, text=True, capture_output=True
        )
        assert result.returncode == 0
        assert "PHASE_CONFIG_INVALID" in result.stderr and "atm-bd install atm-bd-lite" in result.stderr
        assert json.loads(result.stdout)["result"] == "refused"


def test_reinstall_removes_only_recorded_stale_files_in_all_harnesses(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "plugin"
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".atm-bd").mkdir()
    (repo / ".atm-bd/installed.toml").write_text('[atm-bd]\nversion = "0.1"\n', encoding="utf-8")
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "resolve", lambda _name: CoreProfile())
    monkeypatch.setattr(plugins, "__version__", "0.24.0")
    for kind in ("skills", "agents", "references"):
        (source / kind / "example").mkdir(parents=True)
        (source / kind / "example/a.md").write_text("v1", encoding="utf-8")
        for harness in (".claude", ".codex", ".cursor"):
            directory = repo / harness / kind / "example"
            directory.mkdir(parents=True)
            (directory / "legacy.md").write_text("pre-existing", encoding="utf-8")

    (source / "skills/old-skill/nested").mkdir(parents=True)
    (source / "skills/old-skill/nested/old.py").write_text("old", encoding="utf-8")
    (source / "skills/example/stale.py").write_text("stale", encoding="utf-8")
    _install_with_shared("example", repo)
    for harness in (".claude", ".codex", ".cursor"):
        for relative in ("skills/old-skill/nested", "skills/example"):
            cache = repo / harness / relative / "__pycache__"
            cache.mkdir()
            stem = "old" if "old-skill" in relative else "stale"
            (cache / f"{stem}.cpython-311.pyc").write_bytes(b"compiled")
            if stem == "stale":
                (cache / "unrelated.cpython-311.pyc").write_bytes(b"user cache")
        for kind in ("skills", "agents", "references"):
            directory = repo / harness / kind / "example"
            assert (directory / "a.md").read_text() == "v1"
            assert (directory / "legacy.md").read_text() == "pre-existing"
            (directory / "user.md").write_text("mine", encoding="utf-8")
    for kind in ("skills", "agents", "references"):
        (source / kind / "example/a.md").unlink()
        (source / kind / "example/b.md").write_text("v2", encoding="utf-8")
    (repo / ".cursor/skills/old-skill/nested/old.py").unlink()
    (source / "skills/old-skill/nested/old.py").unlink()
    (source / "skills/old-skill/nested").rmdir()
    (source / "skills/old-skill").rmdir()
    (source / "skills/example/stale.py").unlink()

    _install_with_shared("example", repo)
    for harness in (".claude", ".codex", ".cursor"):
        assert not (repo / harness / "skills/old-skill").exists()
        assert (repo / harness / "skills").is_dir()
        cache = repo / harness / "skills/example/__pycache__"
        assert not (cache / "stale.cpython-311.pyc").exists()
        assert (cache / "unrelated.cpython-311.pyc").read_bytes() == b"user cache"
        for kind in ("skills", "agents", "references"):
            directory = repo / harness / kind / "example"
            assert not (directory / "a.md").exists()
            assert (directory / "b.md").read_text() == "v2"
            assert (directory / "user.md").read_text() == "mine"
            assert (directory / "legacy.md").read_text() == "pre-existing"
    record = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())
    assert "skills/atm-beads/templates/pr-create.md.j2" in record["atm-bd"]["shared"]["files"]
    assert [p for p in record["atm-bd"]["plugins"]["example"]["files"] if not _shared_path(p)] == [
        "agents/example/b.md",
        "references/example/b.md",
        "skills/example/b.md",
    ]


def test_reinstall_formulas_only_preserves_user_files(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "plugin"
    formulas = source / "formulas"
    formulas.mkdir(parents=True)
    (formulas / "f1.formula.json").write_text("v1", encoding="utf-8")
    (formulas / "old/nested").mkdir(parents=True)
    (formulas / "old/nested/old.formula.json").write_text("old", encoding="utf-8")
    repo = tmp_path / "repo"
    repo.mkdir()
    target = repo / ".claude/skills/example/formulas"
    target.mkdir(parents=True)
    (target / "user.formula.json").write_text("mine", encoding="utf-8")
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "resolve", lambda _name: CoreProfile())
    monkeypatch.setattr(plugins, "__version__", "0.24.0")
    copies = []
    copy_file = plugins.shutil.copy2

    def record_copy(source_file, destination):
        copies.append((Path(source_file).name, Path(destination)))
        return copy_file(source_file, destination)

    monkeypatch.setattr(plugins.shutil, "copy2", record_copy)
    _install_with_shared("example", repo)
    assert (target / "f1.formula.json").read_text() == "v1"
    (formulas / "f1.formula.json").unlink()
    (formulas / "old/nested/old.formula.json").unlink()
    (formulas / "old/nested").rmdir()
    (formulas / "old").rmdir()
    (formulas / "f2.formula.json").write_text("v2", encoding="utf-8")
    _install_with_shared("example", repo)

    assert sorted(path.name for path in target.iterdir()) == ["f2.formula.json", "user.formula.json"]
    assert (target / "f2.formula.json").read_text() == "v2"
    assert (target / "user.formula.json").read_text() == "mine"
    assert sum(name == "f1.formula.json" for name, _ in copies) == 3
    assert sum(name == "f2.formula.json" for name, _ in copies) == 3
    for harness in (".claude", ".codex", ".cursor"):
        assert not (repo / harness / "formulas").exists()
        assert (repo / harness / "skills/example/formulas/f2.formula.json").read_text() == "v2"
        assert not (repo / harness / "skills/example/formulas/f1.formula.json").exists()
        assert not (repo / harness / "skills/example/templates").exists()  # shared kit templates: one copy
        assert (repo / harness / "skills/atm-beads/templates/pr-create.md.j2").is_file()
    assert not (repo / ".beads").exists()
    record = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())
    assert [p for p in record["atm-bd"]["plugins"]["example"]["files"] if not _shared_path(p)] == [
        "skills/example/formulas/f2.formula.json"
    ]


def test_install_role_manifest_copies_roles_with_hashes_and_replaces_drift(tmp_path: Path, monkeypatch, capsys) -> None:
    source = tmp_path / "plugin"
    skill = source / "skills/example"
    (skill / "roles/nested").mkdir(parents=True)
    (skill / "roles/nested/qa.md").write_text("qa", encoding="utf-8")
    (skill / "roles/architect.md").write_text("architect", encoding="utf-8")
    (skill / "SKILL.md").write_text("skill", encoding="utf-8")
    (source / "roles.toml").write_text(
        '[roles]\nqa = "skills/example/roles/nested/qa.md"\narchitect = "skills/example/roles/architect.md"\n',
        encoding="utf-8",
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    user = repo / ".example/qa/user.md"
    user.parent.mkdir(parents=True)
    user.write_text("user", encoding="utf-8")
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "resolve", lambda _name: CoreProfile())
    monkeypatch.setattr(plugins, "__version__", "0.24.0")

    _install_with_shared("example", repo)
    assert plugins.role_files("example") == {
        "qa": (skill / "roles/nested/qa.md").resolve(),
        "architect": (skill / "roles/architect.md").resolve(),
    }
    written = sorted(
        path.relative_to(repo).as_posix()
        for path in repo.rglob("*.md")
        if not _shared_path("/".join(path.relative_to(repo).parts[1:]))
    )
    assert written == sorted(
        [f"{harness}/skills/example/SKILL.md" for harness in (".claude", ".codex", ".cursor")]
        + [f"{harness}/roles/{role}.md" for harness in (".claude", ".codex", ".cursor") for role in ("qa", "architect")]
        + [".example/qa/user.md"]
    )
    manifest = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())["atm-bd"]["plugins"]["example"]
    assert [p for p in manifest["files"] if not _shared_path(p)] == [
        "roles/architect.md",
        "roles/qa.md",
        "skills/example/SKILL.md",
    ]
    for harness in plugins.HARNESS_DIRS:
        assert (repo / harness / "roles/qa.md").read_text() == "qa"
        assert (repo / harness / "roles/architect.md").read_text() == "architect"
    assert manifest["sha256"] == {
        f"{harness}/{relative}": plugins._sha256(repo / harness / relative)
        for harness in plugins.HARNESS_DIRS
        for relative in manifest["files"]
    }

    drifted = repo / ".claude/roles/qa.md"
    drifted.write_text("local edit", encoding="utf-8")
    capsys.readouterr()
    _install_with_shared("example", repo)
    assert ".claude/roles/qa.md was edited locally; replaced." in capsys.readouterr().out
    assert drifted.read_text() == "qa"

    (source / "roles.toml").write_text('[roles]\narchitect = "skills/example/roles/architect.md"\n', encoding="utf-8")
    _install_with_shared("example", repo)
    for harness in plugins.HARNESS_DIRS:
        assert not (repo / harness / "roles/qa.md").exists()
        assert (repo / harness / "roles/architect.md").is_file()


def test_profiles_with_overlapping_role_keys_install_distinct_basenames_once(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("ATM_HOME", str(tmp_path / "atm-home"))
    lite = plugins.registry()["atm-bd-lite"]
    fixture = tmp_path / "neutral-fixture"
    (fixture / "roles").mkdir(parents=True)
    (fixture / "roles/reviewer.atm-bd.md").write_text("reviewer", encoding="utf-8")
    (fixture / "roles/neutral-quality.md").write_text("neutral quality", encoding="utf-8")
    shared = fixture / "roles/reviewer.atm-bd.md"
    (fixture / "roles.toml").write_text(
        '[roles]\nlead = "roles/reviewer.atm-bd.md"\n'
        'qa = "roles/neutral-quality.md"\n'
        'reviewer = "roles/reviewer.atm-bd.md"\n',
        encoding="utf-8",
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(plugins, "registry", lambda: {"atm-bd-lite": lite, "neutral-fixture": fixture})
    duplicate_destinations = []
    copy_file = plugins.shutil.copy2

    def track_shared_copy(source, destination):
        if Path(source).resolve() == shared.resolve():
            duplicate_destinations.append(Path(destination))
        return copy_file(source, destination)

    monkeypatch.setattr(plugins.shutil, "copy2", track_shared_copy)
    _install_with_shared("atm-bd-lite", repo)
    _install_with_shared("neutral-fixture", repo)
    expected = {
        ".claude/roles/lead.md": "lead",
        ".claude/roles/dev.md": "dev",
        ".claude/roles/quality-mgr.atm-bd.md": "quality",
        ".claude/roles/reviewer.atm-bd.md": "reviewer",
        ".claude/roles/neutral-quality.md": "neutral quality",
    }
    for harness in plugins.HARNESS_DIRS:
        for relative, content in expected.items():
            path = repo / relative.replace(".claude", harness, 1)
            if relative.endswith("/lead.md"):
                source = plugins.role_files("atm-bd-lite")["lead"]
                assert path.read_bytes() == source.read_bytes()
            elif relative.endswith("/dev.md"):
                source = plugins.role_files("atm-bd-lite")["dev"]
                assert path.read_bytes() == source.read_bytes()
            elif relative.endswith("/quality-mgr.atm-bd.md"):
                source = plugins.role_files("atm-bd-lite")["qa"]
                assert path.read_bytes() == source.read_bytes()
            else:
                assert path.read_text(encoding="utf-8") == content
    assert duplicate_destinations == [repo / harness / "roles/reviewer.atm-bd.md" for harness in plugins.HARNESS_DIRS]

    capsys.readouterr()
    _install_with_shared("atm-bd-lite", repo)
    _install_with_shared("neutral-fixture", repo)
    assert "edited locally" not in capsys.readouterr().out


@pytest.mark.parametrize("value", ["roles/missing.md", "../outside.md", "/absolute.md"])
def test_install_refuses_invalid_role_file_before_writes(tmp_path: Path, monkeypatch, value: str) -> None:
    source = tmp_path / "plugin"
    source.mkdir()
    manifest = source / "roles.toml"
    manifest.write_text(f'[roles]\nqa = "{value}"\n', encoding="utf-8")
    repo = tmp_path / "repo"
    repo.mkdir()
    sentinel = repo / "user.txt"
    sentinel.write_text("unchanged", encoding="utf-8")
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "resolve", lambda _name: CoreProfile())
    reason = (
        f"role 'qa' file {value!r} is missing or outside the plugin"
        if value == "roles/missing.md"
        else "role 'qa' must name a relative file inside the plugin"
    )
    with pytest.raises(plugins.RoleManifestError) as caught:
        _install_with_shared("example", repo)
    assert caught.value.refusal.id.name == "PLUGIN_UNAVAILABLE"
    assert str(caught.value) == (
        f"PLUGIN_UNAVAILABLE: plugin=example, reason={reason} Fix {manifest} or restore the declared role file, "
        "then retry `atm-bd install example`."
    )
    assert list(repo.iterdir()) == [sentinel] and sentinel.read_text() == "unchanged"


def test_install_writes_nothing_through_a_symlinked_plugin_role_directory(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "plugin"
    (source / "roles").mkdir(parents=True)
    (source / "roles/qa.md").write_text("role", encoding="utf-8")
    (source / "roles.toml").write_text('[roles]\nqa = "roles/qa.md"\n', encoding="utf-8")
    repo = tmp_path / "repo"
    repo.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (repo / ".example").symlink_to(outside, target_is_directory=True)
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "resolve", lambda _name: CoreProfile())
    monkeypatch.setattr(plugins, "__version__", "0.24.0")
    _install_with_shared("example", repo)
    assert list(outside.iterdir()) == []


def test_install_merges_agent_registries_and_preserves_registered_agents(tmp_path, monkeypatch, capsys):
    import yaml

    source = tmp_path / "plugin"
    (source / "agents").mkdir(parents=True)
    (source / "roles").mkdir()
    (source / "agents/new.md").write_text("new")
    (source / "agents/shared.md").write_text("profile shared")
    (source / "roles/extension.md").write_text("extension")
    (source / "roles.toml").write_text('[roles]\ndev = "agents/new.md"\nqa = "roles/extension.md"\n')
    (source / "agents/registry.yaml").write_text(
        'agents:\n  new:\n    path: agents/new.md\n    version: "2"\n'
        '  shared:\n    path: agents/shared.md\n    version: "2"\n'
        '  old:\n    path: agents/not-shipped.md\n    version: "2"\n'
        'skills:\n  added:\n    version: "2"\n'
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    for harness in plugins.HARNESS_DIRS:
        agents = repo / harness / "agents"
        agents.mkdir(parents=True)
        for name in ("old", "shared", "unlisted"):
            (agents / f"{name}.md").write_text(name)
        (agents / "unlisted.md").write_text("---\nversion: 3.2.1\ndescription: [invalid\n---\nbody\n")
        (agents / "registry.yaml").write_text(
            'agents:\n  old:\n    path: agents/old.md\n    version: "1"\n'
            '  shared:\n    path: agents/shared.md\n    version: "1"\n'
            'skills:\n  existing:\n    version: "1"\n'
        )
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "__version__", "1.0")
    _install_with_shared("example", repo)
    assert capsys.readouterr().err == ""
    for harness in plugins.HARNESS_DIRS:
        agents = repo / harness / "agents"
        registry = yaml.safe_load((agents / "registry.yaml").read_text())
        assert set(registry["agents"]) == {
            "old",
            "shared",
            "new",
            "unlisted",
            "plan-scope-reviewer",
            "critical-plan-reviewer",
            "ceremony-qa",
        }
        assert registry["agents"]["unlisted"] == {
            "path": "agents/unlisted.md",
            "version": "3.2.1",
            "generated_by": "atm-bd",
        }
        assert registry["agents"]["old"]["path"] == "agents/old.md"
        assert registry["agents"]["old"]["version"] == "1"
        assert registry["agents"]["shared"]["version"] == "2"
        assert set(registry["skills"]) == {"existing", "added"}
        assert (agents / "new.md").read_text() == "new"
        assert (agents / "shared.md").read_text() == "profile shared"
        assert all((repo / harness / entry["path"]).is_file() for entry in registry["agents"].values())
        assert (repo / harness / "roles/new.md").read_text() == "new"
        assert (repo / harness / "roles/extension.md").read_text() == "extension"
    (source / "agents/registry.yaml").unlink()
    (source / "agents/new.md").unlink()
    (source / "roles.toml").write_text('[roles]\nqa = "roles/extension.md"\n')
    _install_with_shared("example", repo)
    for harness in plugins.HARNESS_DIRS:
        agents = repo / harness / "agents"
        assert (agents / "registry.yaml").is_file() and (agents / "new.md").is_file()
        assert "new" in yaml.safe_load((agents / "registry.yaml").read_text())["agents"]


@pytest.mark.parametrize("problem", ["missing", "malformed", "incoming_malformed"])
def test_invalid_agent_registry_refuses_before_any_writes(tmp_path: Path, monkeypatch, problem: str) -> None:
    source = tmp_path / "profile"
    (source / "agents").mkdir(parents=True)
    (source / "agents/new.md").write_text("new agent")
    repo = tmp_path / "repo"
    registry = repo / ".cursor/agents/registry.yaml"
    registry.parent.mkdir(parents=True)
    registry.write_text("agents:\n  absent:\n    path: agents/absent.md\n" if problem == "missing" else "agents: {}\n")
    if problem == "malformed":
        registry.write_text("agents: [invalid\n")
    if problem == "incoming_malformed":
        registry = source / "agents/registry.yaml"
        registry.write_text("agents: [invalid\n")
    (repo / "sentinel").write_text("keep")
    before = {p.relative_to(repo): p.read_bytes() if p.is_file() else None for p in repo.rglob("*")}
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "__version__", "1.0")

    with pytest.raises(plugins.AgentRegistryError) as failure:
        _install_with_shared("example", repo)

    assert failure.value.refusal.id is not None
    assert str(registry) in str(failure.value)
    if problem == "missing":
        assert "absent" in str(failure.value)
        assert "; remove the entry or restore the file, then rerun atm-bd install example" in str(failure.value)
    else:
        assert f"fix the YAML at {registry}, then rerun atm-bd install example" in str(failure.value)
    assert {p.relative_to(repo): p.read_bytes() if p.is_file() else None for p in repo.rglob("*")} == before


def test_shared_agent_registry_is_not_a_collision_or_local_edit(tmp_path, monkeypatch, capsys):
    import yaml

    sources = {}
    for name in ("first", "second"):
        source = tmp_path / name
        (source / "agents").mkdir(parents=True)
        (source / f"agents/{name}.md").write_text(name)
        (source / "agents/registry.yaml").write_text(f"agents:\n  {name}:\n    path: agents/{name}.md\n")
        sources[name] = source
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(plugins, "registry", lambda: sources)
    monkeypatch.setattr(plugins, "__version__", "1.0")
    _install_with_shared("first", repo)
    _install_with_shared("second", repo)
    for harness in plugins.HARNESS_DIRS:
        registry = yaml.safe_load((repo / harness / "agents/registry.yaml").read_text())
        assert set(registry["agents"]) == {
            "first",
            "second",
            "plan-scope-reviewer",
            "critical-plan-reviewer",
            "ceremony-qa",
        }
    assert not (repo / "site/reports").exists()
    _install_with_shared("first", repo)
    assert "registry.yaml was edited locally; replaced" not in capsys.readouterr().out


def test_interpreter_ignore_is_appended_once(tmp_path):
    directory = tmp_path / ".atm-bd"
    directory.mkdir()
    ignore = directory / ".gitignore"
    ignore.write_text("local-cache/")
    plugins._record_interpreter(directory)
    assert ignore.read_text() == "local-cache/\npython\n"
    plugins._record_interpreter(directory)
    assert ignore.read_text() == "local-cache/\npython\n"
    assert (directory / "python").read_text().strip() == str(Path(sys.executable).absolute())


def test_reinstall_keeps_configured_policy_params(tmp_path: Path, monkeypatch, capsys) -> None:
    source = tmp_path / "plugin"
    skill = source / "skills/example"
    skill.mkdir(parents=True)
    (skill / "policy.toml").write_text('[params]\ndev_agent = ""\nqa_agent = ""\n', encoding="utf-8")
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "resolve", lambda _name: CoreProfile())
    _install_with_shared("example", repo)
    installed = repo / ".claude/skills/example/policy.toml"
    installed.write_text('[params]\ndev_agent = "dev-1"\nqa_agent = "qa-1"\n', encoding="utf-8")
    (skill / "policy.toml").write_text(
        '[params]\ndev_agent = ""\nqa_agent = ""\nland_template = "land.j2"\n', encoding="utf-8"
    )
    capsys.readouterr()
    _install_with_shared("example", repo)

    params = tomllib.loads(installed.read_text(encoding="utf-8"))["params"]
    assert params == {"dev_agent": "dev-1", "qa_agent": "qa-1", "land_template": "land.j2"}
    assert "edited locally" not in capsys.readouterr().out


def test_second_profile_shares_one_kit_template_copy_per_harness(tmp_path: Path, monkeypatch) -> None:
    sources = {}
    for name in ("example", "other"):
        sources[name] = tmp_path / name
        (sources[name] / "skills" / name).mkdir(parents=True)
        (sources[name] / "skills" / name / "SKILL.md").write_text(name, encoding="utf-8")
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(plugins, "registry", lambda: sources)
    monkeypatch.setattr(plugins, "resolve", lambda _name: CoreProfile())
    monkeypatch.setattr(plugins, "__version__", "0.24.0")
    _install_with_shared("example", repo)
    _install_with_shared("other", repo)
    _install_with_shared("example", repo)  # a reinstall must not remove the copy the other profile also records
    for harness in plugins.HARNESS_DIRS:
        copies = sorted(p.relative_to(repo / harness).as_posix() for p in (repo / harness).rglob("pr-create.md.j2"))
        assert copies == ["skills/atm-beads/templates/pr-create.md.j2"]


def test_fresh_lite_install_lints_without_dangling_kit_references(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda _repo: "test")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setattr("atm_bd.session_start.install.install", lambda *_args, **_kwargs: None)
    install_sc_gh_stack(tmp_path)
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    monkeypatch.chdir(tmp_path)
    assert cli.main(["lint", "--profile", "atm-bd-lite"]) == 0, capsys.readouterr().err
