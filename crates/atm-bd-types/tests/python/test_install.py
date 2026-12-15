import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import cli, plugins, profile
from atm_bd.cron_errors import CommandFailure
from atm_bd.profile import CoreProfile
from conftest import install_sc_gh_stack


def test_copy_file_records_source_across_venv_symlink(tmp_path):
    source_root = tmp_path / "environment/lib/python3.11/site-packages/atm_bd"
    source_root.mkdir(parents=True)
    source = source_root / "templates/example.j2"
    source.parent.mkdir()
    source.write_text("template", encoding="utf-8")
    managed_root = tmp_path / "home/.local/share/atm-bd/venvs/atm-bd-0.25.25/lib/python3.11/site-packages/atm_bd"
    managed_root.parent.mkdir(parents=True)
    managed_root.symlink_to(source_root, target_is_directory=True)
    repo = tmp_path / "repo"
    repo.mkdir()
    destination = repo / ".atm-bd/atm-beads/templates/example.j2"
    destination.parent.mkdir(parents=True)
    records = []

    plugins._copy_file(
        source,
        destination,
        repo,
        records,
        "atm-bd@0.25.25",
        managed_root,
        "atm-bd-lite",
        "copytree",
    )

    assert records[0]["source"] == "templates/example.j2"


def test_editable_profile_installs_symlinked_assets_and_records_source(tmp_path, monkeypatch):
    package = tmp_path / "package"
    assets = package / "assets"
    assets.mkdir(parents=True)
    skills = package / "skills/example"
    (skills / "formulas").mkdir(parents=True)
    (skills / "SKILL.md").write_text("skill")
    (skills / "formulas/flow.toml").write_text("formula")
    (assets / "skills").symlink_to(package / "skills", target_is_directory=True)
    (assets / "profile.toml").write_text('version = "1.0"\n')
    repo = tmp_path / "repo"
    repo.mkdir()
    dist = SimpleNamespace(metadata={"Name": "example"}, version="1.0")
    monkeypatch.setattr(plugins, "registry", lambda: {"example": assets})
    monkeypatch.setattr(plugins, "entry_points", lambda **_kwargs: [SimpleNamespace(name="example", dist=dist)])
    monkeypatch.setattr(plugins, "__version__", "1.0")
    copies = []
    original = plugins._copy_file

    def record_copy(*args):
        result = original(*args)
        copies.append(args[3][-1])
        return result

    monkeypatch.setattr(plugins, "_copy_file", record_copy)
    plugins.install("example", repo)
    assert (repo / ".atm-bd/example/formulas/flow.toml").read_text() == "formula"
    assert any(r["source"] == "skills/example/formulas/flow.toml" for r in copies)


def write_quality_policy(repo: Path) -> None:
    policy = repo / ".claude/project/quality-policy.md"
    policy.parent.mkdir(parents=True, exist_ok=True)
    policy.write_text("# Repository Quality Policy\n")
    architecture = repo / "docs/architecture.md"
    architecture.parent.mkdir(parents=True, exist_ok=True)
    architecture.write_text("# Architecture and routing\n")


def _shared_path(path: str) -> bool:
    return path.startswith(("skills/atm-beads/", "skills/plan-hardening/")) or path in {
        "agents/registry.yaml",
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
    monkeypatch.setattr(plugins, "resolve", lambda _name, _repo: CoreProfile())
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
    assert all(
        (
            path.relative_to(repo).as_posix()
            if path.relative_to(repo).parts[0] == ".atm-bd"
            else path.relative_to(repo / path.relative_to(repo).parts[0]).as_posix()
        )
        in manifest
        for path in shared
    )
    assert all(path.relative_to(repo).as_posix() in shared_manifest["sha256"] for path in shared)
    assert (repo / ".claude/skills/example/SKILL.md").read_text() == "skill"
    for harness in plugins.HARNESS_DIRS:
        assert (repo / harness / "skills/atm-beads/SKILL.md").is_file()
        assert not (repo / harness / "skills/atm-beads/resources").exists()
    assert (repo / ".atm-bd/atm-beads/resources/planning.md").is_file()
    assert (repo / ".atm-bd/atm-beads/templates/pr-create.md.j2").read_bytes() == (
        plugins.SHARED_TEMPLATES / "pr-create.md.j2"
    ).read_bytes()
    for harness in plugins.HARNESS_DIRS:
        assert not (repo / harness / "skills/example/diagrams").exists()
        assert not (repo / harness / "skills/example/tests").exists()
    assert (repo / ".claude/agents/example.md").read_text() == "agent"
    assert (repo / ".claude/skills/example/references/guide.md").read_text() == "guide"
    assert not (repo / ".atm-bd/install-records.json").exists()
    install_report = repo / "site/reports" / cli._reports_version(repo) / "example/install.html"
    assert install_report.is_file() and 'report-status" content="pass' in install_report.read_text()
    assert '[extension]\nversion = "1.0"' in (repo / ".atm-bd/installed.toml").read_text()
    assert "python =" not in (repo / ".atm-bd/installed.toml").read_text()
    assert not (repo / ".atm-bd/python").exists()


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
    loaded = profile._Loaded(config, atm_bd_lite.PhaseProfile(), context("atm-bd-lite", tmp_path))
    monkeypatch.setattr(cli, "_load", lambda *_args, **_kwargs: loaded)
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli.phase, "_raw", lambda *_: {})
    with pytest.raises(CommandFailure, match=f"PLUGIN_UNAVAILABLE.*{re.escape(remedy)}"):
        cli.verify("p", cwd=tmp_path)


def test_unknown_plugin_fails(tmp_path: Path, capsys) -> None:
    assert cli.main(["install", "missing", "--repo", str(tmp_path)]) == 1
    assert "`atm-bd install missing`" in capsys.readouterr().err


def test_install_bundled_lite(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda _repo: "test")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("ATM_HOME", str(tmp_path / "atm-home"))
    monkeypatch.setattr("atm_bd.session_start.install.install", lambda *_args, **_kwargs: None)
    install_sc_gh_stack(tmp_path)
    assert not (tmp_path / "pyproject.toml").exists()
    assert not (tmp_path / ".claude/project/quality-policy.md").exists()
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    assert "Missing quality policy:" in capsys.readouterr().out
    assert (tmp_path / ".atm-bd/atm-bd-lite/resources/pour.md").is_file()
    write_quality_policy(tmp_path)
    assert cli.main(["lint", "--profile", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    assert (tmp_path / ".claude/skills/atm-bd-lite/SKILL.md").is_file()
    assert (tmp_path / ".claude/skills/atm-bd-lite/profile.toml").is_file()
    assert (tmp_path / ".claude/skills/atm-bd-lite/scripts/atm_bd_bootstrap.py").is_file()
    for formula in ("sprint-group", "phase-end", "finding-group"):  # paths named in roles/lead.md and triage templates
        assert (tmp_path / f".atm-bd/atm-bd-lite/formulas/{formula}.formula.toml.j2").is_file()
    assert not (tmp_path / ".beads/formulas").exists()
    assert (tmp_path / ".atm-bd/atm-beads/templates/pr-create.md.j2").is_file()
    role_names = {path.name for path in plugins.role_files("atm-bd-lite").values()}
    assert role_names == {"lead.md", "dev.md", "quality-mgr.atm-bd.md", "architect.md"}
    record = tomllib.loads((tmp_path / ".atm-bd/installed.toml").read_text())
    plugin = record["atm-bd"]["plugins"]["atm-bd-lite"]
    for source in plugins.role_files("atm-bd-lite").values():
        installed = tmp_path / ".atm-bd/atm-bd-lite/roles" / source.name
        assert installed.read_bytes() == source.read_bytes()
        assert plugin["sha256"][installed.relative_to(tmp_path).as_posix()] == plugins._sha256(installed)
        assert all(not (tmp_path / harness / "roles" / source.name).exists() for harness in plugins.HARNESS_DIRS)
        extension = installed.with_name(source.name.removesuffix(".md") + ".repo.md")
        assert extension.is_file() and extension.read_bytes() == b""
        assert extension.relative_to(tmp_path).as_posix() not in plugin["sha256"]
    assert not (tmp_path / ".atm-bd-lite").exists()
    source_templates = plugins.registry()["atm-bd-lite"] / "skills/atm-bd-lite/templates"
    for source in source_templates.rglob("*.j2"):
        installed = tmp_path / ".atm-bd/atm-bd-lite/templates" / source.relative_to(source_templates)
        assert installed.read_bytes() == source.read_bytes()
        assert plugin["sha256"][installed.relative_to(tmp_path).as_posix()] == plugins._sha256(installed)
    assert not list((tmp_path / ".claude/skills/atm-bd-lite/scripts").glob("*-impl.py"))
    assert "python" not in record["atm-bd"]
    assert not (tmp_path / ".atm-bd/python").exists()
    assert (tmp_path / "site/reports" / cli._reports_version(tmp_path) / "atm-bd-lite/install.html").is_file()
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
    monkeypatch.setattr(plugins, "resolve", lambda _name, _repo: CoreProfile())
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
        for kind in ("skills", "agents"):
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
        assert (repo / harness / "skills/old-skill").exists()
        assert (repo / harness / "skills").is_dir()
        cache = repo / harness / "skills/example/__pycache__"
        assert (cache / "stale.cpython-311.pyc").exists()
        assert (cache / "unrelated.cpython-311.pyc").read_bytes() == b"user cache"
        for kind in ("skills", "agents"):
            directory = repo / harness / kind / "example"
            assert (directory / "a.md").exists()
            assert (directory / "b.md").read_text() == "v2"
            assert (directory / "user.md").read_text() == "mine"
            assert (directory / "legacy.md").read_text() == "pre-existing"
    record = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())
    assert ".atm-bd/atm-beads/templates/pr-create.md.j2" in record["atm-bd"]["shared"]["files"]
    assert [p for p in record["atm-bd"]["plugins"]["example"]["files"] if not _shared_path(p)] == [
        "agents/example/b.md",
        "skills/example/b.md",
        "skills/example/references/example/b.md",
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
    target = repo / ".atm-bd/example/formulas"
    target.mkdir(parents=True)
    (target / "user.formula.json").write_text("mine", encoding="utf-8")
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "resolve", lambda _name, _repo: CoreProfile())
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

    assert sorted(path.name for path in target.iterdir()) == [
        "f1.formula.json",
        "f2.formula.json",
        "old",
        "user.formula.json",
    ]
    assert (target / "f2.formula.json").read_text() == "v2"
    assert (target / "user.formula.json").read_text() == "mine"
    assert sum(name == "f1.formula.json" for name, _ in copies) == 1
    assert sum(name == "f2.formula.json" for name, _ in copies) == 1
    for harness in (".claude", ".codex", ".cursor"):
        assert not (repo / harness / "formulas").exists()
        assert not (repo / harness / "skills/example/formulas").exists()
        assert not (repo / harness / "skills/atm-beads/templates").exists()
    assert (repo / ".atm-bd/atm-beads/templates/pr-create.md.j2").is_file()
    assert not (repo / ".beads").exists()
    record = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())
    assert [p for p in record["atm-bd"]["plugins"]["example"]["files"] if not _shared_path(p)] == [
        ".atm-bd/example/formulas/f2.formula.json"
    ]


def test_install_role_manifest_copies_roles_with_hashes_and_preserves_drift(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    source = tmp_path / "plugin"
    skill = source / "skills/example"
    (skill / "roles/nested").mkdir(parents=True)
    (skill / "roles/nested/qa.md").write_text("qa")
    (skill / "roles/architect.md").write_text("architect")
    (skill / "SKILL.md").write_text("skill")
    (source / "roles.toml").write_text(
        '[roles]\nqa = "skills/example/roles/nested/qa.md"\narchitect = "skills/example/roles/architect.md"\n'
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "__version__", "0.24.0")
    _install_with_shared("example", repo)
    roles = repo / ".atm-bd/example/roles"
    assert (roles / "qa.md").read_text() == "qa"
    assert (roles / "architect.md").read_text() == "architect"
    assert all(not (repo / harness / "roles/qa.md").exists() for harness in plugins.HARNESS_DIRS)
    manifest = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())["atm-bd"]["plugins"]["example"]
    assert manifest["sha256"][".atm-bd/example/roles/qa.md"] == plugins._sha256(roles / "qa.md")
    (roles / "qa.md").write_text("local edit")
    capsys.readouterr()
    _install_with_shared("example", repo)
    assert (roles / "qa.md").read_text() == "qa"
    _install_with_shared("example", repo)
    assert (roles / "qa.md").read_text() == "qa"
    (source / "roles.toml").write_text('[roles]\narchitect = "skills/example/roles/architect.md"\n')
    _install_with_shared("example", repo)
    assert (roles / "qa.md").exists()
    assert (roles / "architect.md").is_file()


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
    write_quality_policy(repo)
    _install_with_shared("atm-bd-lite", repo)
    _install_with_shared("neutral-fixture", repo)
    for source in plugins.role_files("atm-bd-lite").values():
        assert (repo / ".atm-bd/atm-bd-lite/roles" / source.name).read_bytes() == source.read_bytes()
    for name in ("reviewer.atm-bd.md", "neutral-quality.md"):
        assert (repo / ".atm-bd/neutral-fixture/roles" / name).read_bytes() == (fixture / "roles" / name).read_bytes()
    assert duplicate_destinations == [repo / ".atm-bd/neutral-fixture/roles/reviewer.atm-bd.md"]
    assert all(not (repo / h / "roles/reviewer.atm-bd.md").exists() for h in plugins.HARNESS_DIRS)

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
    monkeypatch.setattr(plugins, "resolve", lambda _name, _repo: CoreProfile())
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
    monkeypatch.setattr(plugins, "resolve", lambda _name, _repo: CoreProfile())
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
        assert not (repo / harness / "roles/new.md").exists()
    assert (repo / ".atm-bd/example/roles/new.md").read_text() == "new"
    assert (repo / ".atm-bd/example/roles/extension.md").read_text() == "extension"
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


def test_record_install_does_not_create_interpreter_pointer(tmp_path):
    plugins.record_install(tmp_path, "example", "1.0", bead_prefix="demo")
    assert not (tmp_path / ".atm-bd/python").exists()


def test_reinstall_keeps_configured_policy_params(tmp_path: Path, monkeypatch, capsys) -> None:
    source = tmp_path / "plugin"
    skill = source / "skills/example"
    skill.mkdir(parents=True)
    (skill / "policy.toml").write_text('[params]\ndev_agent = ""\nqa_agent = ""\n', encoding="utf-8")
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "resolve", lambda _name, _repo: CoreProfile())
    _install_with_shared("example", repo)
    installed = repo / ".atm-bd/example/policy.toml"
    installed.write_text('[params]\ndev_agent = "dev-1"\nqa_agent = "qa-1"\n', encoding="utf-8")
    (skill / "policy.toml").write_text(
        '[params]\ndev_agent = ""\nqa_agent = ""\nland_template = "land.j2"\n', encoding="utf-8"
    )
    capsys.readouterr()
    _install_with_shared("example", repo)

    params = tomllib.loads(installed.read_text(encoding="utf-8"))["params"]
    assert params == {"dev_agent": "", "qa_agent": "", "land_template": "land.j2"}


def test_second_profile_shares_one_kit_template_copy_per_harness(tmp_path: Path, monkeypatch) -> None:
    sources = {}
    for name in ("example", "other"):
        sources[name] = tmp_path / name
        (sources[name] / "skills" / name).mkdir(parents=True)
        (sources[name] / "skills" / name / "SKILL.md").write_text(name, encoding="utf-8")
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(plugins, "registry", lambda: sources)
    monkeypatch.setattr(plugins, "resolve", lambda _name, _repo: CoreProfile())
    monkeypatch.setattr(plugins, "__version__", "0.24.0")
    _install_with_shared("example", repo)
    _install_with_shared("other", repo)
    _install_with_shared("example", repo)  # a reinstall must not remove the copy the other profile also records
    copies = sorted(p.relative_to(repo).as_posix() for p in repo.rglob("pr-create.md.j2"))
    assert copies == [".atm-bd/atm-beads/templates/pr-create.md.j2"]


def test_fresh_lite_install_lints_without_dangling_kit_references(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda _repo: "test")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setattr("atm_bd.session_start.install.install", lambda *_args, **_kwargs: None)
    install_sc_gh_stack(tmp_path)
    assert not (tmp_path / "pyproject.toml").exists()
    assert not (tmp_path / ".claude/project/quality-policy.md").exists()
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    assert "Missing quality policy:" in capsys.readouterr().out
    assert (tmp_path / ".atm-bd/atm-bd-lite/resources/pour.md").is_file()
    write_quality_policy(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["lint", "--profile", "atm-bd-lite"]) == 0, capsys.readouterr().err


def test_profile_registry_hash_is_recorded_after_shared_merge(tmp_path, monkeypatch):
    """Doctor must not see a fresh install's registry.yaml as locally modified."""
    import hashlib

    source = tmp_path / "first"
    (source / "agents").mkdir(parents=True)
    (source / "agents/first.md").write_text("first")
    (source / "agents/registry.yaml").write_text("agents:\n  first:\n    path: agents/first.md\n")
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(plugins, "registry", lambda: {"first": source})
    monkeypatch.setattr(plugins, "__version__", "1.0")
    _install_with_shared("first", repo)
    record = tomllib.loads((repo / ".atm-bd/installed.toml").read_text(encoding="utf-8"))
    manifests = [record["atm-bd"].get("shared", {}), *record["atm-bd"].get("plugins", {}).values()]
    checked = 0
    for manifest in manifests:
        for relative, digest in manifest.get("sha256", {}).items():
            if relative.endswith("agents/registry.yaml"):
                assert hashlib.sha256((repo / relative).read_bytes()).hexdigest() == digest, relative
                checked += 1
    assert checked


def test_install_into_repo_without_pyproject_uses_atm_bd_version(tmp_path):
    from atm_bd import __version__

    (tmp_path / ".git").mkdir()
    assert not (tmp_path / "pyproject.toml").exists()
    assert cli._reports_version(tmp_path) == f"v{__version__}"


def test_upgrade_removes_recorded_legacy_resources_only(tmp_path, monkeypatch):
    source, repo = tmp_path / "plugin", tmp_path / "repo"
    repo.mkdir()
    (source / "skills/example/resources").mkdir(parents=True)
    (source / "skills/example/resources/pour.md").write_text("new")
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "resolve", lambda _name, _repo: CoreProfile())
    monkeypatch.setattr(plugins, "__version__", "0.24.0")
    (repo / ".atm-bd").mkdir()
    (repo / ".atm-bd/installed.toml").write_text(
        '[atm-bd.plugins.example]\nfiles = ["skills/example/resources/pour.md"]\n'
        '[atm-bd.shared]\nfiles = ["skills/atm-beads/resources/planning.md"]\n'
    )
    for harness in plugins.HARNESS_DIRS:
        for skill, filename in (("example", "pour.md"), ("atm-beads", "planning.md")):
            folder = repo / harness / "skills" / skill / "resources"
            folder.mkdir(parents=True)
            (folder / filename).write_text("old")
            (folder / "user.md").write_text("keep")
    _install_with_shared("example", repo)
    for harness in plugins.HARNESS_DIRS:
        for skill, filename in (("example", "pour.md"), ("atm-beads", "planning.md")):
            folder = repo / harness / "skills" / skill / "resources"
            assert not (folder / filename).exists()
            assert (folder / "user.md").read_text() == "keep"
    assert (repo / ".atm-bd/example/resources/pour.md").read_text() == "new"


def test_install_keeps_existing_role_repo_extension(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda _repo: "test")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("ATM_HOME", str(tmp_path / "atm-home"))
    monkeypatch.setattr("atm_bd.session_start.install.install", lambda *_args, **_kwargs: None)
    install_sc_gh_stack(tmp_path)
    extension = tmp_path / ".atm-bd/atm-bd-lite/roles/architect.repo.md"
    extension.parent.mkdir(parents=True)
    extension.write_text("repo directive\n", encoding="utf-8")
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    assert extension.read_text(encoding="utf-8") == "repo directive\n"
