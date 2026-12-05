import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from atm_bd import cli, plugins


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
    assert "unknown plugin" in capsys.readouterr().err


def test_install_bundled_lite(tmp_path: Path) -> None:
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    assert (tmp_path / ".claude/skills/atm-bd-lite/SKILL.md").is_file()
    assert (tmp_path / ".claude/skills/atm-bd-lite/profile.toml").is_file()
    assert (tmp_path / ".claude/skills/atm-bd-lite/scripts/atm_bd_bootstrap.py").is_file()
    record = tomllib.loads((tmp_path / ".atm-bd/installed.toml").read_text())
    assert record["atm-bd"]["python"] == str(Path(sys.executable).absolute())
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
