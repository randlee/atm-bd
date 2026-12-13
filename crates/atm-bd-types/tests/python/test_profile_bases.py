"""Profile-base conflict checks use paths rather than file contents."""

import hashlib
from pathlib import Path

from atm_bd.lint import lint


def test_lint_compares_paths_not_contents(tmp_path: Path) -> None:
    lines = ["[atm-bd]\n"]
    for name, filename, text in (("a", "shared.j2", "first"), ("b", "shared.j2", "second")):
        relative = f".atm-bd/{name}/templates/{filename}"
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        digest = hashlib.sha256(text.encode()).hexdigest()
        lines.append(f'[atm-bd.plugins.{name}.sha256]\n"{relative}" = "{digest}"\n')
    (tmp_path / ".atm-bd/installed.toml").write_text("".join(lines))
    assert any("a, b" in finding for finding in lint(tmp_path))


def test_shared_upgrade_refused_but_install_and_reinstall_allowed() -> None:
    import pytest
    from atm_bd.plugins import _check_shared_upgrade

    installed = {
        "a": {"files": [".atm-bd/common/formulas/a"], "version": "1.0"},
        "b": {"files": [".atm-bd/common/formulas/a"], "version": "1.0"},
    }
    _check_shared_upgrade("a", "common", "1.0", installed)
    _check_shared_upgrade("c", "common", "2.0", installed)
    with pytest.raises(ValueError, match="Cannot upgrade a alone.*b.*common"):
        _check_shared_upgrade("a", "common", "2.0", installed)
    _check_shared_upgrade("a", "common", "2.0", {"a": installed["a"]})


def test_lint_reports_base_profile_conflict(tmp_path: Path) -> None:
    digest = hashlib.sha256(b"content").hexdigest()
    for owner in ("base", "a"):
        path = tmp_path / ".atm-bd" / owner / "templates" / "same.j2"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("content")
    (tmp_path / ".atm-bd/installed.toml").write_text(
        '[atm-bd.plugins.a]\nfiles = [".atm-bd/base/templates/same.j2"]\n[atm-bd.plugins.a.sha256]\n'
        f'".atm-bd/a/templates/same.j2" = "{digest}"\n'
        f'".atm-bd/base/templates/same.j2" = "{digest}"\n'
    )
    assert any("provided by base base and profile a" in item for item in lint(tmp_path))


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
    repo = tmp_path / "repo"
    repo.mkdir()
    plugins.install("a", repo)
    plugins.record_install(repo, "a", "1.0", bead_prefix="t")
    assert (repo / ".atm-bd/common/formulas/common.toml").read_text() == "formula"
    assert (repo / ".atm-bd/common/roles/dev.md").read_text() == "role"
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
    (package_b / "bases/common/formulas/common.toml").write_text("updated")
    plugins.install("b", repo)
    plugins.record_install(repo, "b", "1.0", bead_prefix="t")
    assert 'base = "common"' not in (repo / ".atm-bd/installed.toml").read_text()
    assert len(list((repo / ".atm-bd").rglob("common.toml"))) == 1
    assert lint(repo) == []
    (package_b / "bases/common/formulas/common.toml").write_text("different")
    with pytest.raises(
        plugins.BaseSourceConflict,
        match=r"BASE_SOURCE_CONFLICT.*package_b.*package_a.*common/formulas/common.toml.*matching",
    ) as refusal:
        plugins.install("b", repo)
    assert refusal.value.code == "BASE_SOURCE_CONFLICT"
    (package_b / "bases/common/formulas/common.toml").write_text("updated")
    (roots["a"] / "profile.toml").write_text('version = "2.0"\nbase = "common"\n')
    with pytest.raises(ValueError, match="Cannot upgrade a alone"):
        plugins.install("a", repo)
