"""Installed profile lint compares copied files with the selected wheel."""

from pathlib import Path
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


def test_assets_probe_uses_isolated_python(tmp_path, monkeypatch):
    import subprocess

    commands = []
    monkeypatch.setattr(lint_module.runpy, "run_path", lambda _path: {"selected": lambda *_args: "/venv/bin/python"})

    def run(args, **kwargs):
        commands.append(args)
        return subprocess.CompletedProcess(args, 0, "/venv/assets\n", "")

    monkeypatch.setattr(lint_module.subprocess, "run", run)

    assert lint_module._assets(tmp_path, "demo") == Path("/venv/assets")
    assert commands[0][1] == "-Ic"


def test_references_report_line_and_remedy(tmp_path):
    file = tmp_path / ".claude/skills/demo/SKILL.md"
    file.parent.mkdir(parents=True)
    file.write_text("# Demo\n[missing](missing.md)\n```text\n[example](ignore.md)\n```\n")
    result, count = lint_module._references(tmp_path, {str(file.relative_to(tmp_path)): (file, "demo")})
    assert count == 1
    assert len(result) == 1
    assert ".claude/skills/demo/SKILL.md:2: missing.md: not found; fix the reference" in result[0]


def test_repo_supplied_quality_policy_has_add_remedy(tmp_path):
    rel = ".atm-bd/atm-bd-lite/roles/quality-mgr.atm-bd.md"
    source = tmp_path / rel
    source.parent.mkdir(parents=True)
    source.write_text("Read `.claude/project/quality-policy.md` before every review.\n")

    findings, count = lint_module._references(tmp_path, {rel: (source, "atm-bd-lite")})

    assert count == 1
    assert len(findings) == 1
    assert findings[0].startswith(f"REFERENCE_NOT_FOUND:\n{rel}:1:")
    assert findings[0].endswith("add .claude/project/quality-policy.md (the repo's quality policy)")


def test_shared_copies_identical_or_conflicting(tmp_path, monkeypatch):
    import tomlkit

    roots = {}
    for name, content in (("a", "same"), ("b", "same")):
        root = tmp_path / name
        root.mkdir()
        (root / "profile.toml").write_text('version = "1.0"\n')
        source = root / "shared.md"
        source.write_text(content)
        roots[name] = source
    shared = tmp_path / ".claude/skills/shared/SKILL.md"
    shared.parent.mkdir(parents=True)
    shared.write_text("same")
    record = tmp_path / ".atm-bd/installed.toml"
    record.parent.mkdir()
    record.write_text(tomlkit.dumps({"atm-bd": {"plugins": {"a": {}, "b": {}}}}))
    monkeypatch.setattr(lint_module, "_assets", lambda repo, name: roots[name].parent)
    monkeypatch.setattr(lint_module, "_inventory", lambda root, name: {".claude/skills/shared/SKILL.md": roots[name]})
    assert lint_module.lint(tmp_path) == []
    roots["b"].write_text("different")
    import hashlib

    expected = f".claude/skills/shared/SKILL.md: shared copies differ: a={hashlib.sha256(b'same').hexdigest()[:8]}, b={hashlib.sha256(b'different').hexdigest()[:8]}; reinstall with matching versions"
    assert lint_module.lint(tmp_path) == [expected]
    roots["b"].write_text("same")
    shared.write_text("edited")
    assert lint_module.lint(tmp_path) == [".claude/skills/shared/SKILL.md: differs from a wheel; run atm-bd install a"]


def test_template_references_follow_consumer_roots(tmp_path):
    root = tmp_path / ".atm-bd/demo"
    (root / "formulas").mkdir(parents=True)
    (root / "templates").mkdir()
    (root / "templates/task.j2").write_text("ok")
    file = root / "formulas/flow.toml.j2"
    file.write_text('template = "templates/task.j2"\n--template docs/missing.j2\n')
    findings, count = lint_module._references(tmp_path, {str(file.relative_to(tmp_path)): (file, "demo")})
    assert count == 2
    assert len(findings) == 1
    assert ".atm-bd/demo/formulas/flow.toml.j2:2: docs/missing.j2: not found" in findings[0]


def test_distinct_profile_paths_do_not_conflict(tmp_path, monkeypatch):
    import tomlkit

    record = tmp_path / ".atm-bd/installed.toml"
    record.parent.mkdir()
    record.write_text(tomlkit.dumps({"atm-bd": {"plugins": {"a": {}, "b": {}}}}))
    paths = {}
    for name in ("a", "b"):
        root = tmp_path / f"wheel-{name}"
        root.mkdir()
        source = root / "source.md"
        source.write_text(name)
        rel = f".claude/skills/{name}/SKILL.md"
        target = tmp_path / rel
        target.parent.mkdir(parents=True)
        target.write_text(name)
        paths[name] = (root, rel, source)
    monkeypatch.setattr(lint_module, "_assets", lambda repo, name: paths[name][0])
    monkeypatch.setattr(lint_module, "_inventory", lambda root, name: {paths[name][1]: paths[name][2]})
    assert lint_module.lint(tmp_path) == []


def test_placeholder_expansions_check_every_profile_and_source_harness(tmp_path):
    file = tmp_path / ".codex/skills/demo/SKILL.md"
    file.parent.mkdir(parents=True)
    file.write_text("`.atm-bd/<profile>/resources/pour.md`\n`<harness>/skills/x/SKILL.md`\n")
    for name in ("a", "b"):
        (tmp_path / f".atm-bd/{name}/resources").mkdir(parents=True)
    (tmp_path / ".atm-bd/a/resources/pour.md").write_text("ok")
    claude = tmp_path / ".claude/skills/x/SKILL.md"
    claude.parent.mkdir(parents=True)
    claude.write_text("ok")
    paths = {str(file.relative_to(tmp_path)): (file, "a")}
    findings, count = lint_module._references(tmp_path, paths, {"a", "b"})
    assert count == 3
    assert len(findings) == 2
    assert all(f.startswith("REFERENCE_NOT_FOUND:\n") for f in findings)
    assert any(".atm-bd/b/resources/pour.md: not found; fix the reference in" in f for f in findings)
    assert any(".codex/skills/x/SKILL.md: not found; fix the reference in" in f for f in findings)
    (tmp_path / ".atm-bd/b/resources/pour.md").write_text("ok")
    codex = tmp_path / ".codex/skills/x/SKILL.md"
    codex.parent.mkdir(parents=True)
    codex.write_text("ok")
    assert lint_module._references(tmp_path, paths, {"a", "b"}) == ([], 3)


def test_profile_template_harness_placeholder_checks_all_harnesses(tmp_path):
    rel = ".atm-bd/demo/templates/triage.xml.j2"
    file = tmp_path / rel
    file.parent.mkdir(parents=True)
    file.write_text("`<harness>/skills/x/SKILL.md`\n")
    claude = tmp_path / ".claude/skills/x/SKILL.md"
    claude.parent.mkdir(parents=True)
    claude.write_text("ok")
    findings, count = lint_module._references(tmp_path, {rel: (file, "demo")})
    assert count == 3
    assert len(findings) == 2
    assert any(".codex/skills/x/SKILL.md: not found" in item for item in findings)
    assert any(".cursor/skills/x/SKILL.md: not found" in item for item in findings)


def test_unknown_harness_placeholder_reports_error_id_and_remedy(tmp_path):
    rel = "unknown/skills/demo/SKILL.md"
    source = tmp_path / rel
    source.parent.mkdir(parents=True)
    source.write_text("`<harness>/skills/x/SKILL.md`\n")
    findings, count = lint_module._references(tmp_path, {rel: (source, "demo")})

    assert count == 0
    assert len(findings) == 1
    assert findings[0].startswith(f"HARNESS_UNKNOWN: {rel}:1:")
    assert findings[0].endswith(f"fix reference in {source}")


def test_missing_pour_has_typed_error_and_wheel_remedy(tmp_path, monkeypatch, capsys):
    record = tmp_path / ".atm-bd/installed.toml"
    record.parent.mkdir()
    record.write_text("[atm-bd.plugins.a]\n[atm-bd.plugins.b]\n")
    roots = {}
    for name in ("a", "b"):
        root = tmp_path / f"wheel-{name}"
        root.mkdir()
        shared = root / "SKILL.md"
        shared.write_text("skill")
        pour = root / "pour.md"
        pour.write_text("pour")
        roots[name] = (root, shared, pour)
    shared_target = tmp_path / ".codex/skills/atm-beads/SKILL.md"
    shared_target.parent.mkdir(parents=True)
    shared_target.write_text("skill")
    target = tmp_path / ".atm-bd/a/resources/pour.md"
    target.parent.mkdir(parents=True)
    target.write_text("pour")
    monkeypatch.setattr(lint_module, "_assets", lambda repo, name: roots[name][0])
    monkeypatch.setattr(
        lint_module,
        "_inventory",
        lambda root, name: {
            ".codex/skills/atm-beads/SKILL.md": roots[name][1],
            f".atm-bd/{name}/resources/pour.md": roots[name][2],
        },
    )
    from atm_bd import cli

    assert cli.main(["lint", "--repo", str(tmp_path)]) == 1
    assert (
        "POUR_FILE_MISSING: b: .atm-bd/b/resources/pour.md not found; run atm-bd install b" in capsys.readouterr().out
    )
    monkeypatch.setattr(
        lint_module,
        "_inventory",
        lambda root, name: {
            ".codex/skills/atm-beads/SKILL.md": roots[name][1],
        },
    )
    findings = lint_module.lint(tmp_path)
    assert (
        "POUR_FILE_MISSING: b: .atm-bd/b/resources/pour.md not found; add resources/pour.md to the b profile wheel"
        in findings
    )
