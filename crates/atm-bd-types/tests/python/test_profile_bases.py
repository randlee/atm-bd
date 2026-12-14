"""Profile-base conflict checks use paths rather than file contents."""

from pathlib import Path

from atm_bd.lint import lint


def test_lint_compares_paths_not_contents(tmp_path: Path, monkeypatch) -> None:
    from atm_bd import lint as lint_module

    inventories = {}
    for name, text in (("a", "first"), ("b", "second")):
        skill = tmp_path / ".claude/skills" / name / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("skill")
        path = tmp_path / ".atm-bd" / name / "formulas/shared.toml"
        path.parent.mkdir(parents=True)
        path.write_text(text)
        inventories[name] = {str(path.relative_to(tmp_path)): path}
    monkeypatch.setattr(lint_module, "_assets", lambda repo, name: Path(name))
    monkeypatch.setattr(lint_module, "_inventory", lambda root, name: inventories[name])
    assert any("a, b" in finding for finding in lint(tmp_path))


def test_lint_reports_base_profile_conflict(tmp_path: Path, monkeypatch) -> None:
    from atm_bd import lint as lint_module

    skill = tmp_path / ".claude/skills/a/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("skill")
    inventory = {}
    for owner in ("base", "a"):
        path = tmp_path / ".atm-bd" / owner / "formulas/same.toml"
        path.parent.mkdir(parents=True)
        path.write_text("content")
        inventory[str(path.relative_to(tmp_path))] = path
    monkeypatch.setattr(lint_module, "_assets", lambda repo, name: Path(name))
    monkeypatch.setattr(lint_module, "_inventory", lambda root, name: inventory)
    assert any("provided by a, base base" in item for item in lint(tmp_path))


def test_install_and_shared_base_sources(tmp_path: Path, monkeypatch) -> None:
    import pytest
    from atm_bd import plugins

    package_a, package_b = tmp_path / "package_a", tmp_path / "package_b"
    roots = {}
    for package, name in ((package_a, "a"), (package_b, "b")):
        root = package / "assets"
        root.mkdir(parents=True)
        (root / "profile.toml").write_text(f'name = "{name}"\nversion = "1.0"\nbase = "common"\n')
        for relative, text in (
            ("formulas/common.toml", "formula"),
            ("roles/dev.md", "role"),
            ("templates/a.j2", "template"),
        ):
            file = package / "bases/common" / relative
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text)
        (package / "bases/common/templates/user.local.j2").write_text("local")
        roots[name] = root
    monkeypatch.setattr(plugins, "registry", lambda: roots)
    monkeypatch.setattr(plugins, "specs", lambda: {"a": "package_a:Profile", "b": "package_b:Profile"})
    monkeypatch.setattr(plugins.resources, "files", lambda name: {"package_a": package_a, "package_b": package_b}[name])
    from atm_bd import lint as lint_module

    monkeypatch.setattr(lint_module, "_assets", lambda repo, name: roots[name])
    repo = tmp_path / "repo"
    repo.mkdir()
    plugins.install("a", repo)
    plugins.record_install(repo, "a", "1.0", bead_prefix="t")
    assert (repo / ".atm-bd/common/formulas/common.toml").read_text() == "formula"
    assert (repo / ".atm-bd/common/roles/dev.md").read_text() == "role"
    template = repo / ".atm-bd/common/templates/a.j2"
    assert template.read_text() == "template"
    import tomllib

    manifest = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())["atm-bd"]["plugins"]["a"]
    assert manifest["sha256"][".atm-bd/common/templates/a.j2"] == plugins._sha256(template)
    assert not (repo / ".atm-bd/a/formulas/common.toml").exists()
    assert not (repo / ".atm-bd/common/templates/user.local.j2").exists()
    local = repo / ".atm-bd/common/templates/user.local.j2"
    local.write_text("repo local")
    (package_a / "bases/common/formulas/common.toml").write_text("updated")
    (roots["a"] / "profile.toml").write_text('version = "1.1"\nbase = "common"\n')
    plugins.install("a", repo)
    plugins.record_install(repo, "a", "1.1", bead_prefix="t")
    assert (repo / ".atm-bd/common/formulas/common.toml").read_text() == "updated"
    assert local.read_text() == "repo local"
    (package_b / "bases/common/formulas/common.toml").write_text("different")
    with pytest.raises(
        plugins.BaseSourceConflict,
        match=r"BASE_SOURCE_CONFLICT.*package_b.*package_a.*common/formulas/common.toml.*matching",
    ) as refusal:
        plugins.install("b", repo)
    assert refusal.value.code == "BASE_SOURCE_CONFLICT"
    (package_b / "bases/common/formulas/common.toml").write_text("updated")
    plugins.install("b", repo)
    plugins.record_install(repo, "b", "1.0", bead_prefix="t")
    assert 'base = "common"' not in (repo / ".atm-bd/installed.toml").read_text()
    assert len(list((repo / ".atm-bd").rglob("common.toml"))) == 1
    assert lint(repo) == []
    (roots["a"] / "profile.toml").write_text('version = "2.0"\nbase = "common"\n')
    (package_a / "bases/common/formulas/common.toml").write_text("newer")
    before = (repo / ".atm-bd/installed.toml").read_bytes()
    with pytest.raises(ValueError, match="Cannot upgrade a alone"):
        plugins.install("a", repo)
    assert (repo / ".atm-bd/installed.toml").read_bytes() == before
    assert (repo / ".atm-bd/common/formulas/common.toml").read_text() == "updated"
    # Once both packages ship the same new base, one CLI call upgrades both profiles.
    import shutil
    import tomllib
    from types import SimpleNamespace

    from atm_bd import cli

    (package_b / "bases/common/formulas/common.toml").write_text("newer")
    (roots["b"] / "profile.toml").write_text('version = "2.0"\nbase = "common"\n')
    monkeypatch.setattr(cli, "context", lambda name, repo, _phase, argv: SimpleNamespace(profile=name, beads_repo=repo))
    monkeypatch.setattr(cli.repo_config, "_prefix", lambda repo: "t")
    monkeypatch.setattr(plugins, "install_shared_assets", lambda *args, **kwargs: None)
    monkeypatch.setattr(cli, "_write_install_report", lambda *args: None)
    monkeypatch.setattr(plugins, "implementation", lambda *args: None)

    installs = []
    failure_repo = tmp_path / "failure-repo"
    shutil.copytree(repo, failure_repo)
    fail = [True]

    class Profile:
        def install(self, ctx):
            installs.append(ctx.profile)
            if ctx.beads_repo == failure_repo and ctx.profile == "b" and fail[0]:
                raise RuntimeError("peer hook failed")
            plugins.install(ctx.profile, ctx.beads_repo)
            return []

    monkeypatch.setattr(plugins, "resolve", lambda *args: Profile())
    copies = []
    copy_file = plugins._copy_file

    def counted(source, destination, *args):
        if ".atm-bd/common/" in destination.as_posix():
            copies.append(destination)
        return copy_file(source, destination, *args)

    monkeypatch.setattr(plugins, "_copy_file", counted)
    with pytest.raises(cli.CommandFailure, match="Shared-base upgrade failed for b.*run atm-bd install b"):
        cli.install("a", failure_repo)
    fail[0] = False
    cli.install("b", failure_repo)
    assert lint(failure_repo) == []
    installs.clear()
    copies.clear()
    cli.install("a", repo)
    manifest = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())["atm-bd"]["plugins"]
    assert manifest["a"]["version"] == manifest["b"]["version"] == "2.0"
    assert (repo / ".atm-bd/common/formulas/common.toml").read_text() == "newer"
    assert copies == [repo / ".atm-bd/common/formulas/common.toml"]
    assert installs == ["a", "b"]
    assert lint(repo) == []
