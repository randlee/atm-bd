import shlex
import subprocess
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import cli, plugins
from atm_bd.cache_preflight import BEADS_CACHE_COMMIT, CachePreflightError
from atm_bd.profile import CoreProfile


def test_install_copies_local_plugin_assets(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "plugin"
    (source / "skills" / "example").mkdir(parents=True)
    (source / "skills" / "example" / "SKILL.md").write_text("skill", encoding="utf-8")
    (source / "agents").mkdir()
    (source / "agents" / "example.md").write_text("agent", encoding="utf-8")
    (source / "references").mkdir()
    (source / "references" / "guide.md").write_text("guide", encoding="utf-8")
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".atm-bd").mkdir()
    (repo / ".atm-bd/installed.toml").write_text('[extension]\nversion = "1.0"\n', encoding="utf-8")
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "resolve", lambda _name: CoreProfile())
    monkeypatch.setattr(plugins, "require_cache", lambda: None)
    monkeypatch.setattr(plugins, "__version__", "0.22.0")
    monkeypatch.setattr("atm_bd.__version__", "0.22.0")

    assert cli.main(["install", "example", "--repo", str(repo)]) == 0
    assert (repo / ".claude/skills/example/SKILL.md").read_text() == "skill"
    assert (repo / ".claude/agents/example.md").read_text() == "agent"
    assert (repo / ".claude/references/guide.md").read_text() == "guide"
    assert '[extension]\nversion = "1.0"' in (repo / ".atm-bd/installed.toml").read_text()
    assert f'python = "{Path(sys.executable).absolute()}"' in (repo / ".atm-bd/installed.toml").read_text()
    assert (repo / ".atm-bd/python").read_text().strip() == str(Path(sys.executable).absolute())
    cli._check_installed_version(repo, override=False)


def test_unknown_plugin_fails(tmp_path: Path, capsys) -> None:
    assert cli.main(["install", "missing", "--repo", str(tmp_path)]) == 1
    assert "`atm-bd install missing`" in capsys.readouterr().err


def test_install_bundled_lite(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(plugins, "require_cache", lambda: None)
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    assert (tmp_path / ".claude/skills/atm-bd-lite/SKILL.md").is_file()
    assert (tmp_path / ".claude/skills/atm-bd-lite/profile.toml").is_file()
    assert (tmp_path / ".claude/skills/atm-bd-lite/scripts/atm_bd_bootstrap.py").is_file()
    assert (tmp_path / ".atm-bd-lite/qa/qa-role.md").is_file()
    record = tomllib.loads((tmp_path / ".atm-bd/installed.toml").read_text())
    assert record["atm-bd"]["python"] == str(Path(sys.executable).absolute())
    assert record["atm-bd"]["plugins"]["atm-bd-lite"]["roles"] == {"qa": "roles/quality-mgr.atm-bd.md"}
    assert (tmp_path / ".atm-bd/python").read_text().strip() == str(Path(sys.executable).absolute())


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
    import json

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
        assert result.returncode == (0 if hook_mode else 1)
        assert "PHASE_CONFIG_INVALID" in result.stderr and "run `atm-bd install`" in result.stderr
        if hook_mode:
            assert result.stdout.strip() == '{"result":"not-applicable"}'


@pytest.mark.parametrize("version", [None, "0.1.9"])
def test_install_refuses_missing_or_wrong_cache_before_any_write(tmp_path: Path, monkeypatch, capsys, version) -> None:
    from atm_bd import cache_preflight

    source = tmp_path / "source"
    (source / "skills").mkdir(parents=True)
    repo = tmp_path / "repo"
    repo.mkdir()
    sentinel = repo / "untouched.txt"
    sentinel.write_text("original")
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "resolve", lambda _name: CoreProfile())

    def load(name):
        assert name == "bd_cache_rs"
        if version is None:
            raise ModuleNotFoundError("No module named 'bd_cache_rs'")
        return SimpleNamespace(__version__=version)

    monkeypatch.setattr(cache_preflight.importlib, "import_module", load)
    reason = (
        "bd_cache_rs cannot be imported: No module named 'bd_cache_rs'"
        if version is None
        else "bd_cache_rs version is '0.1.9'; required 0.2.0"
    )
    expected = (
        f"CACHE_UNAVAILABLE: reason={reason}\n"
        "Build and install bd-cache-rs 0.2.0 into this Python environment, then retry:\n"
        "bd_cache_build_dir=$(mktemp -d)\n"
        'git clone https://github.com/randlee/beads-cache.git "$bd_cache_build_dir/beads-cache"\n'
        f'git -C "$bd_cache_build_dir/beads-cache" checkout {BEADS_CACHE_COMMIT}\n'
        '(cd "$bd_cache_build_dir/beads-cache" && uvx maturin==1.16.0 build --locked --release '
        '--manifest-path crates/bd-cache-py/Cargo.toml --out "$bd_cache_build_dir/wheels")\n'
        f'uv pip install --python {shlex.quote(sys.executable)} "$bd_cache_build_dir"/wheels/bd_cache_rs-0.2.0-*.whl'
    )
    with pytest.raises(CachePreflightError) as caught:
        plugins.install("example", repo)
    assert caught.value.refusal.id.name == "CACHE_UNAVAILABLE"
    assert str(caught.value) == expected
    assert cli.main(["install", "example", "--repo", str(repo)]) == 1
    assert capsys.readouterr().err == expected + "\n"
    assert list(repo.iterdir()) == [sentinel]
    assert sentinel.read_text() == "original"


def test_preflight_accepts_importable_exact_cache(monkeypatch) -> None:
    from atm_bd import cache_preflight

    calls = []
    monkeypatch.setattr(
        cache_preflight.importlib,
        "import_module",
        lambda name: calls.append(name) or SimpleNamespace(__version__="0.2.0"),
    )
    cache_preflight.require_cache()
    assert calls == ["bd_cache_rs"]


def test_reinstall_removes_only_recorded_stale_files_in_all_harnesses(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "plugin"
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".atm-bd").mkdir()
    (repo / ".atm-bd/installed.toml").write_text('[atm-bd]\nversion = "0.1"\n', encoding="utf-8")
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "resolve", lambda _name: CoreProfile())
    monkeypatch.setattr(plugins, "require_cache", lambda: None)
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
    plugins.install("example", repo)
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

    plugins.install("example", repo)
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
    assert record["atm-bd"]["plugins"]["example"]["files"] == [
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
    target = repo / ".beads/formulas"
    target.mkdir(parents=True)
    (target / "user.formula.json").write_text("mine", encoding="utf-8")
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "resolve", lambda _name: CoreProfile())
    monkeypatch.setattr(plugins, "require_cache", lambda: None)
    monkeypatch.setattr(plugins, "__version__", "0.24.0")
    copies = []
    copy_file = plugins.shutil.copy2

    def record_copy(source_file, destination):
        copies.append((Path(source_file).name, Path(destination)))
        return copy_file(source_file, destination)

    monkeypatch.setattr(plugins.shutil, "copy2", record_copy)
    plugins.install("example", repo)
    assert (target / "f1.formula.json").read_text() == "v1"
    (formulas / "f1.formula.json").unlink()
    (formulas / "old/nested/old.formula.json").unlink()
    (formulas / "old/nested").rmdir()
    (formulas / "old").rmdir()
    (formulas / "f2.formula.json").write_text("v2", encoding="utf-8")
    plugins.install("example", repo)

    assert sorted(path.name for path in target.iterdir()) == ["f2.formula.json", "user.formula.json"]
    assert (target / "f2.formula.json").read_text() == "v2"
    assert (target / "user.formula.json").read_text() == "mine"
    assert sum(name == "f1.formula.json" for name, _ in copies) == 1
    assert sum(name == "f2.formula.json" for name, _ in copies) == 1
    for harness in (".claude", ".codex", ".cursor"):
        assert not (repo / harness / "formulas").exists()
    record = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())
    assert record["atm-bd"]["plugins"]["example"]["files"] == ["formulas/f2.formula.json"]


def test_install_role_manifest_copies_and_replaces_owned_roles(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "plugin"
    (source / "roles/nested").mkdir(parents=True)
    (source / "roles/nested/old.md").write_text("plugin v1", encoding="utf-8")
    (source / "roles/architect.md").write_text("architect", encoding="utf-8")
    (source / "developer.md").write_text("developer", encoding="utf-8")
    (source / "roles.toml").write_text(
        '[roles]\nqa = "roles/nested/old.md"\narchitect = "roles/architect.md"\ndev = "developer.md"\n',
        encoding="utf-8",
    )
    core = tmp_path / "core-roles"
    core.mkdir()
    (core / "quality-mgr.md").write_text("base v1", encoding="utf-8")
    (core / "publisher.md").write_text("publisher", encoding="utf-8")
    repo = tmp_path / "repo"
    repo.mkdir()
    user = repo / ".example/qa/user.md"
    user.parent.mkdir(parents=True)
    user.write_text("user", encoding="utf-8")
    monkeypatch.setattr(plugins, "registry", lambda: {"example": source})
    monkeypatch.setattr(plugins, "resolve", lambda _name: CoreProfile())
    monkeypatch.setattr(plugins, "require_cache", lambda: None)
    monkeypatch.setattr(plugins, "CORE_ROLES_DIR", core)
    monkeypatch.setattr(plugins, "__version__", "0.24.0")

    plugins.install("example", repo)
    base = repo / ".atm-bd/base"
    assert (base / "qa-role.md").read_text() == "base v1"
    assert (base / "publisher-role.md").read_text() == "publisher"
    assert (repo / ".example/qa/qa-role.md").read_text() == "plugin v1"
    assert (repo / ".example/architect/architect-role.md").read_text() == "architect"
    assert (repo / ".example/dev/dev-role.md").read_text() == "developer"
    record = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())
    manifest = record["atm-bd"]["plugins"]["example"]
    assert manifest["roles"] == {"qa": "roles/nested/old.md", "architect": "roles/architect.md", "dev": "developer.md"}
    assert manifest["files"] == [
        ".atm-bd/base/publisher-role.md",
        ".atm-bd/base/qa-role.md",
        ".example/architect/architect-role.md",
        ".example/dev/dev-role.md",
        ".example/qa/qa-role.md",
    ]

    (source / "roles/nested/old.md").unlink()
    (source / "roles/nested").rmdir()
    (source / "roles/architect.md").unlink()
    (source / "developer.md").unlink()
    (source / "roles/new.md").write_text("plugin v2", encoding="utf-8")
    (source / "roles.toml").write_text('[roles]\nqa = "roles/new.md"\n', encoding="utf-8")
    (core / "quality-mgr.md").write_text("base v2", encoding="utf-8")
    (core / "publisher.md").unlink()
    plugins.install("example", repo)
    assert (base / "qa-role.md").read_text() == "base v2"
    assert not (base / "publisher-role.md").exists()
    assert (repo / ".example/qa/qa-role.md").read_text() == "plugin v2"
    assert not (repo / ".example/architect").exists()
    assert not (repo / ".example/dev").exists()
    assert user.read_text() == "user"
    record = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())
    manifest = record["atm-bd"]["plugins"]["example"]
    assert manifest["roles"] == {"qa": "roles/new.md"}
    assert manifest["files"] == [".atm-bd/base/qa-role.md", ".example/qa/qa-role.md"]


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
    monkeypatch.setattr(plugins, "require_cache", lambda: None)
    reason = (
        f"role 'qa' file {value!r} is missing or outside the plugin"
        if value == "roles/missing.md"
        else "role 'qa' must name a relative file inside the plugin"
    )
    with pytest.raises(plugins.RoleManifestError) as caught:
        plugins.install("example", repo)
    assert caught.value.refusal.id.name == "PLUGIN_UNAVAILABLE"
    assert str(caught.value) == (
        f"PLUGIN_UNAVAILABLE: plugin=example, reason={reason} Fix {manifest} or restore the declared role file, "
        "then retry `atm-bd install example`."
    )
    assert list(repo.iterdir()) == [sentinel] and sentinel.read_text() == "unchanged"


def test_install_refuses_role_destination_outside_repo_before_writes(tmp_path: Path, monkeypatch) -> None:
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
    monkeypatch.setattr(plugins, "require_cache", lambda: None)
    with pytest.raises(plugins.RoleManifestError, match="outside the repo") as caught:
        plugins.install("example", repo)
    assert caught.value.refusal.id.name == "PLUGIN_UNAVAILABLE"
    assert not (repo / ".atm-bd").exists()
    assert list(outside.iterdir()) == []
