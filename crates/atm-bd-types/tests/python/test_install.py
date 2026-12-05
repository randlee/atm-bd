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
    cli._check_installed_version(repo, override=False)


def test_unknown_plugin_fails(tmp_path: Path, capsys) -> None:
    assert cli.main(["install", "missing", "--repo", str(tmp_path)]) == 1
    assert "unknown plugin" in capsys.readouterr().err


def test_install_bundled_lite(tmp_path: Path) -> None:
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    assert (tmp_path / ".claude/skills/atm-bd-lite/SKILL.md").is_file()
    assert (tmp_path / ".claude/skills/atm-bd-lite/profile.toml").is_file()
