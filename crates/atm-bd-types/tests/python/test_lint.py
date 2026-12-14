"""Installed profile lint compares copied files with the selected wheel."""

from types import SimpleNamespace

from atm_bd import lint as lint_module
from atm_bd import plugins


def _install(repo, source, name, monkeypatch):
    skill = source / "skills" / name
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nversion: 1.2.3\n---\n")
    (source / "roles").mkdir()
    (source / "roles/dev.md").write_text("dev role\n")
    (source / "roles.toml").write_text('[roles]\ndev = "roles/dev.md"\n')
    (source / "profile.toml").write_text('version = "1.2.3"\n')
    dist = SimpleNamespace(metadata={"Name": name}, version="1.2.3")
    monkeypatch.setattr(plugins, "registry", lambda: {name: source})
    monkeypatch.setattr(plugins, "entry_points", lambda **kwargs: [SimpleNamespace(name=name, dist=dist)])
    monkeypatch.setattr(lint_module, "_assets", lambda repo, selected: source)
    plugins.install(name, repo)


def test_lint_names_modified_installed_copy_without_install_record(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    _install(repo, tmp_path / "wheel", "example", monkeypatch)
    (repo / ".atm-bd/installed.toml").unlink()
    assert lint_module.lint(repo) == []
    edited = repo / ".codex/skills/example/SKILL.md"
    edited.write_text("locally edited\n")
    findings = lint_module.lint(repo)
    assert len(findings) == 1
    assert ".codex/skills/example/SKILL.md" in findings[0]
    assert "differs from example wheel" in findings[0]
