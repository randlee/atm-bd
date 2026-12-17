"""Profile-base checks distinguish actual repository paths."""

import hashlib
from pathlib import Path

from atm_bd import lint as lint_module

lint = lint_module.lint


def _write_records(repo: Path, hashes: dict[str, dict[str, str]]) -> None:
    import tomlkit

    record = repo / ".atm-bd/installed.toml"
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(
        tomlkit.dumps({"atm-bd": {"plugins": {name: {"sha256": files} for name, files in hashes.items()}}})
    )


def test_lint_keeps_distinct_profile_paths_separate(tmp_path: Path) -> None:
    inventories = {}
    for name, text in (("a", "first"), ("b", "second")):
        skill = tmp_path / ".claude/skills" / name / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("skill")
        path = tmp_path / ".atm-bd" / name / "formulas/shared.toml"
        path.parent.mkdir(parents=True)
        path.write_text(text)
        inventories[name] = {str(path.relative_to(tmp_path)): hashlib.sha256(text.encode()).hexdigest()}
    _write_records(tmp_path, inventories)
    assert lint(tmp_path) == []


def test_lint_keeps_base_and_profile_paths_separate(tmp_path: Path) -> None:
    skill = tmp_path / ".claude/skills/a/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("skill")
    inventory = {}
    for owner in ("base", "a"):
        path = tmp_path / ".atm-bd" / owner / "formulas/same.toml"
        path.parent.mkdir(parents=True)
        path.write_text("content")
        inventory.setdefault(owner, {})[str(path.relative_to(tmp_path))] = hashlib.sha256(b"content").hexdigest()
    _write_records(tmp_path, inventory)
    assert lint(tmp_path) == []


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


def test_compile_and_lint_fail_on_missing_reference_in_shared_base(tmp_path: Path, monkeypatch) -> None:
    import json

    from atm_bd import cli, plugins

    packages, roots = {}, {}
    formula = (
        "---\nrequired_variables: [dev]\nmetadata:\n  examples:\n    default: {dev: dev-agent}\n---\n"
        'formula = "common"\n[[steps]]\nid = "dev"\nassignee = "{{ dev }}"\n'
        'labels = ["stage:dev"]\n[steps.metadata]\ntemplate = "references/task.xml.j2"\n'
    )
    for name in ("alpha", "beta"):
        package = tmp_path / f"package-{name}"
        assets = package / "assets"
        base = package / "bases/common"
        (assets / f"skills/{name}").mkdir(parents=True)
        (assets / "roles").mkdir()
        base.joinpath("formulas").mkdir(parents=True)
        base.joinpath("roles").mkdir()
        (assets / "profile.toml").write_text(f'name = "{name}"\nversion = "1.0"\nbase = "common"\n')
        (assets / f"skills/{name}/profile.toml").write_text(f'name = "{name}"\nversion = "1.0"\nbase = "common"\n')
        (assets / "roles.toml").write_text('[roles]\ndev = "roles/dev.md"\n')
        (assets / "roles/dev.md").write_text("dev role\n")
        (assets / f"skills/{name}/SKILL.md").write_text(f"---\nversion: 1.0\n---\n{name}\n")
        (base / "formulas/common.formula.toml.j2").write_text(formula)
        (base / "roles/dev.md").write_text("dev role\n")
        packages[name], roots[name] = package, assets

    monkeypatch.setattr(plugins, "registry", lambda: roots)
    monkeypatch.setattr(plugins, "specs", lambda: {name: f"package_{name}:Profile" for name in roots})
    monkeypatch.setattr(plugins.resources, "files", lambda name: packages[name.removeprefix("package_")])
    repo = tmp_path / "consumer"
    repo.mkdir()
    plugins.install("alpha", repo)
    plugins.record_install(repo, "alpha", "1.0", bead_prefix="test")
    plugins.install("beta", repo)
    plugins.record_install(repo, "beta", "1.0", bead_prefix="test")
    route_root = tmp_path / "managed-env/assets/skills/alpha/scripts"
    route_root.mkdir(parents=True)
    (tmp_path / "managed-env/assets/profile.toml").write_text('name = "alpha"\nversion = "1.0"\n')
    (tmp_path / "managed-env/assets/roles.toml").write_text('[roles]\ndev = "roles/dev.md"\n')
    monkeypatch.setattr(cli, "_runtime_route_root", lambda _name, _repo: route_root)
    from atm_bd.profile import CoreProfile

    monkeypatch.setattr(plugins, "resolve", lambda *_args: CoreProfile())
    assert cli.compile_profile("alpha", repo) == 1
    report = repo / "site/reports" / cli._reports_version(repo) / "alpha/compiler.json"
    compiled = json.loads(report.read_text())
    assert any("references/task.xml.j2" in issue["message"] for issue in compiled["issues"])
    findings = lint(repo, "alpha")
    assert any("references/task.xml.j2" in finding for finding in findings)
