import sys
import tomllib
from pathlib import Path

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
    cli._check_installed_version(repo, override=False)


def test_unknown_plugin_fails(tmp_path: Path, capsys) -> None:
    assert cli.main(["install", "missing", "--repo", str(tmp_path)]) == 1
    assert "unknown plugin" in capsys.readouterr().err


def test_install_bundled_lite(tmp_path: Path) -> None:
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    assert (tmp_path / ".claude/skills/atm-bd-lite/SKILL.md").is_file()
    assert (tmp_path / ".claude/skills/atm-bd-lite/profile.toml").is_file()
    record = tomllib.loads((tmp_path / ".atm-bd/installed.toml").read_text())
    assert record["atm-bd"]["python"] == str(Path(sys.executable).absolute())


def test_cron_entry_reexecs_from_atm_python3_environment(tmp_path: Path) -> None:
    import os
    import subprocess
    import venv

    repo = tmp_path / "repo"
    cron = repo / ".claude/skills/atm-bd-lite/scripts/atm-bd-cron.py"
    cron.parent.mkdir(parents=True)
    source = Path(__file__).resolve().parents[4] / "plugins/atm-bd-lite/scripts/atm-bd-cron.py"
    cron.write_bytes(source.resolve().read_bytes())
    (repo / ".atm-bd").mkdir()
    (repo / ".atm-bd/installed.toml").write_text(
        f'[atm-bd]\npython = "{Path(sys.executable).absolute()}"\n', encoding="utf-8"
    )
    bare = tmp_path / "bare"
    venv.EnvBuilder(with_pip=False, system_site_packages=False).create(bare)
    invoker = bare / ("Scripts/python.exe" if os.name == "nt" else "bin/python3")
    env = {"PATH": os.defpath, "HOME": os.environ.get("HOME", str(tmp_path))}
    env.update({"ATM_TEAM": "team", "ATM_PHASE": "phase"})
    result = subprocess.run(
        [str(invoker), str(cron)],
        check=False,
        cwd=repo,
        env=env,
        input='{"hook":"cron.tick","phase":"lite"}',
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0, result.stderr
    assert "atm_bd" not in result.stderr


def test_cron_bootstrap_missing_interpreter_has_remedy(tmp_path: Path) -> None:
    import os
    import subprocess
    import venv

    repo = tmp_path / "repo"
    repo.mkdir()
    cron = repo / "cron.py"
    source = Path(__file__).resolve().parents[4] / "plugins/atm-bd-lite/scripts/atm-bd-cron.py"
    cron.write_bytes(source.read_bytes())
    (repo / ".atm-bd").mkdir(parents=True)
    (repo / ".atm-bd/installed.toml").write_text('[atm-bd]\npython = "/missing/python"\n', encoding="utf-8")
    bare = tmp_path / "bare"
    venv.EnvBuilder(with_pip=False).create(bare)
    invoker = bare / ("Scripts/python.exe" if os.name == "nt" else "bin/python3")
    env = {"PATH": os.defpath, "HOME": os.environ.get("HOME", str(tmp_path))}
    result = subprocess.run(
        [str(invoker), str(cron)], check=False, cwd=repo, env=env, text=True, capture_output=True
    )
    assert result.returncode == 1
    assert "PHASE_CONFIG_INVALID" in result.stderr and "re-run atm-bd install" in result.stderr
