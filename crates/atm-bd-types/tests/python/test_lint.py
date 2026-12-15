"""Installed profile lint compares copied files with the selected wheel."""

import hashlib
from types import SimpleNamespace

from atm_bd import lint as lint_module
from atm_bd import plugins


def _record(repo, profiles):
    import tomlkit

    installed = tomlkit.document()
    installed["atm-bd"] = {"plugins": {name: {"sha256": hashes} for name, hashes in profiles.items()}}
    record = repo / ".atm-bd/installed.toml"
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(tomlkit.dumps(installed))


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
    plugins.install(name, repo)
    plugins.record_install(repo, name, "1.2.3", bead_prefix="test")


def test_lint_uses_install_record_to_name_modified_copy(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    _install(repo, tmp_path / "wheel", "example", monkeypatch)
    assert lint_module.lint(repo) == []
    edited = repo / ".claude/skills/example/SKILL.md"
    edited.write_text("locally edited\n")
    findings = lint_module.lint(repo)
    assert len(findings) == 1
    assert ".claude/skills/example/SKILL.md" in findings[0]
    assert "differs from example wheel" in findings[0]
    (repo / ".atm-bd/installed.toml").unlink()
    assert lint_module.lint(repo) == ["PROFILE_NOT_INSTALLED: no profiles; run atm-bd install <profile>"]


def test_lint_does_not_probe_profile_assets(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    rel = ".claude/skills/demo/SKILL.md"
    target = repo / rel
    target.parent.mkdir(parents=True)
    content = "# Demo\n"
    target.write_text(content)
    _record(repo, {"demo": {rel: hashlib.sha256(content.encode()).hexdigest()}})

    def forbidden(*_args, **_kwargs):
        raise AssertionError("lint must read the install record, not probe profile assets")

    monkeypatch.setattr(plugins, "registry", forbidden)
    monkeypatch.setattr(plugins, "entry_points", forbidden)
    assert lint_module.lint(repo) == []


def test_lint_checks_recorded_codex_and_cursor_files(tmp_path):
    for harness in (".codex", ".cursor"):
        repo = tmp_path / harness[1:]
        rel = f"{harness}/skills/demo/SKILL.md"
        target = repo / rel
        target.parent.mkdir(parents=True)
        content = "[dangling](missing.md)\n"
        target.write_text(content)
        _record(repo, {"demo": {rel: hashlib.sha256(content.encode()).hexdigest()}})

        findings = lint_module.lint(repo)
        assert any(rel in finding and "missing.md: not found" in finding for finding in findings)

        target.unlink()
        assert any("missing from demo" in finding for finding in lint_module.lint(repo))

        target.write_text("modified\n")
        assert any("differs from demo wheel" in finding for finding in lint_module.lint(repo))


def test_repo_supplied_quality_policy_has_add_remedy(tmp_path):
    rel = ".atm-bd/atm-bd-lite/roles/quality-mgr.atm-bd.md"
    source = tmp_path / rel
    source.parent.mkdir(parents=True)
    source.write_text("Read `.claude/project/quality-policy.md` before every review.\n")

    remedy = "add .claude/project/quality-policy.md (the repo's quality policy)"
    findings, count = lint_module._references(
        tmp_path,
        {rel: (source, "atm-bd-lite")},
        missing=[{"path": ".claude/project/quality-policy.md", "remedy": remedy}],
    )

    assert count == 1
    assert len(findings) == 1
    assert findings[0].startswith(f"REQUIREMENT_FILE_MISSING:\n{rel}:1:")
    assert findings[0].endswith("add .claude/project/quality-policy.md (the repo's quality policy)")


def test_missing_pour_uses_install_record_for_remedy(tmp_path):
    from tomlkit import dumps

    repo = tmp_path / "repo"
    repo.mkdir()
    skill = ".claude/skills/atm-beads/SKILL.md"
    pour = ".atm-bd/demo/resources/pour.md"
    skill_path = repo / skill
    skill_path.parent.mkdir(parents=True)
    skill_path.write_text("skill\n")
    document = {
        "atm-bd": {
            "plugins": {"demo": {"sha256": {pour: hashlib.sha256(b"wheel").hexdigest()}}},
            "shared": {"sha256": {skill: hashlib.sha256(b"skill\n").hexdigest()}},
        }
    }
    record = repo / ".atm-bd/installed.toml"
    record.parent.mkdir()
    record.write_text(dumps(document))

    findings = lint_module.lint(repo)
    assert f"POUR_FILE_MISSING: demo: {pour} not found; run atm-bd install demo" in findings

    document["atm-bd"]["plugins"]["demo"]["sha256"].clear()
    manifest = ".atm-bd/demo/profile.toml"
    manifest_path = repo / manifest
    manifest_path.parent.mkdir(parents=True)
    manifest_path.write_text("version = '1.0'\n")
    document["atm-bd"]["plugins"]["demo"]["sha256"][manifest] = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    record.write_text(dumps(document))
    assert (
        f"POUR_FILE_MISSING: demo: {pour} not found; add resources/pour.md to the demo profile wheel"
        in lint_module.lint(repo)
    )


def test_references_report_line_and_remedy(tmp_path):
    file = tmp_path / ".claude/skills/demo/SKILL.md"
    file.parent.mkdir(parents=True)
    file.write_text("# Demo\n[missing](missing.md)\n```text\n[example](ignore.md)\n```\n")
    result, count = lint_module._references(tmp_path, {str(file.relative_to(tmp_path)): (file, "demo")})
    assert count == 1
    assert len(result) == 1
    assert ".claude/skills/demo/SKILL.md:2: missing.md: not found; fix the reference" in result[0]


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
    record.write_text(
        tomlkit.dumps(
            {
                "atm-bd": {
                    "plugins": {
                        "a": {"sha256": {".claude/skills/shared/SKILL.md": hashlib.sha256(b"same").hexdigest()}},
                        "b": {"sha256": {".claude/skills/shared/SKILL.md": hashlib.sha256(b"same").hexdigest()}},
                    }
                }
            }
        )
    )
    assert lint_module.lint(tmp_path) == []
    roots["b"].write_text("different")
    document = tomlkit.parse(record.read_text())
    entries = document["atm-bd"]["plugins"]
    entries["b"]["sha256"][".claude/skills/shared/SKILL.md"] = hashlib.sha256(b"different").hexdigest()
    record.write_text(tomlkit.dumps(document))
    expected = f".claude/skills/shared/SKILL.md: shared copies differ: a={hashlib.sha256(b'same').hexdigest()[:8]}, b={hashlib.sha256(b'different').hexdigest()[:8]}; reinstall with matching versions"
    assert lint_module.lint(tmp_path) == [expected]
    roots["b"].write_text("same")
    document["atm-bd"]["plugins"]["b"]["sha256"][".claude/skills/shared/SKILL.md"] = hashlib.sha256(b"same").hexdigest()
    shared.write_text("edited")
    record.write_text(tomlkit.dumps(document))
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


def test_metadata_template_resolves_from_installed_skill_files(tmp_path):
    formula = tmp_path / ".atm-bd/common/formulas/flow.formula.toml.j2"
    formula.parent.mkdir(parents=True)
    formula.write_text('template = "references/task.xml.j2"\n')
    template = tmp_path / ".claude/skills/demo/references/task.xml.j2"
    template.parent.mkdir(parents=True)
    template.write_text("installed template")
    rel_formula = formula.relative_to(tmp_path).as_posix()
    rel_template = template.relative_to(tmp_path).as_posix()
    files = {rel_formula: (formula, "demo"), rel_template: (template, "demo")}
    assert lint_module._references(tmp_path, files) == ([], 1)
    template.unlink()
    findings, count = lint_module._references(tmp_path, files)
    assert count == 1
    assert findings == [
        f"REFERENCE_NOT_FOUND:\n{rel_formula}:1: references/task.xml.j2: not found; run atm-bd install demo"
    ]


def test_shared_base_template_resolves_from_another_installed_profile(tmp_path):
    formula = tmp_path / ".atm-bd/shared/formulas/flow.formula.toml.j2"
    formula.parent.mkdir(parents=True)
    formula.write_text('template = "references/task.xml.j2"\n')
    template = tmp_path / ".claude/skills/lite/references/task.xml.j2"
    template.parent.mkdir(parents=True)
    template.write_text("installed template")
    rel_formula = formula.relative_to(tmp_path).as_posix()
    rel_template = template.relative_to(tmp_path).as_posix()

    findings, count = lint_module._references(
        tmp_path,
        {rel_formula: (formula, "swarm")},
        known_paths={rel_formula, rel_template},
    )

    assert findings == []
    assert count == 1


def test_placeholders_expand_profiles_and_every_harness(tmp_path):
    rel = ".atm-bd/a/templates/triage.xml.j2"
    file = tmp_path / rel
    file.parent.mkdir(parents=True)
    file.write_text("`.atm-bd/<profile>/resources/pour.md`\n`<harness>/skills/x/SKILL.md`\n")
    (tmp_path / ".atm-bd/a/resources").mkdir(parents=True)
    (tmp_path / ".atm-bd/a/resources/pour.md").write_text("a")
    claude = tmp_path / ".claude/skills/x/SKILL.md"
    claude.parent.mkdir(parents=True)
    claude.write_text("ok")
    paths = {rel: (file, "a")}

    findings, count = lint_module._references(tmp_path, paths, {"a", "b"})

    assert count == 5
    assert len(findings) == 3
    assert any(".atm-bd/b/resources/pour.md: not found" in finding for finding in findings)
    assert any(".codex/skills/x/SKILL.md: not found" in finding for finding in findings)
    assert any(".cursor/skills/x/SKILL.md: not found" in finding for finding in findings)
    for harness in (".codex", ".cursor"):
        target = tmp_path / harness / "skills/x/SKILL.md"
        target.parent.mkdir(parents=True)
        target.write_text("ok")
    (tmp_path / ".atm-bd/b/resources").mkdir(parents=True)
    (tmp_path / ".atm-bd/b/resources/pour.md").write_text("b")
    assert lint_module._references(tmp_path, paths, {"a", "b"}) == ([], 5)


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


def test_distinct_profile_paths_do_not_conflict(tmp_path, monkeypatch):

    record = tmp_path / ".atm-bd/installed.toml"
    record.parent.mkdir()
    manifests = {}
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
        manifests[name] = {rel: hashlib.sha256(name.encode()).hexdigest()}
    _record(tmp_path, manifests)
    assert lint_module.lint(tmp_path) == []


def test_command_arguments_runtime_globs_and_skill_relative_references(tmp_path):
    from atm_bd import requirements

    skill = tmp_path / ".claude/skills/demo"
    skill.mkdir(parents=True)
    (skill / "requires.toml").write_text('[[runtime]]\npath = ".atm-bd/demo/*.sqlite3"\n')
    (skill / "helper.md").write_text("helper")
    nested = skill / "references/guide.md"
    nested.parent.mkdir()
    nested.write_text(
        "[helper](helper.md)\n`.atm-bd/demo/cache.sqlite3 --flag value`\n`.atm-bd/demo/missing.txt --flag`\n"
    )
    tables = requirements.installed(tmp_path, plugins.HARNESS_DIRS)
    findings, count = lint_module._references(
        tmp_path, {str(nested.relative_to(tmp_path)): (nested, "demo")}, tables=tables
    )
    assert count == 3
    assert len(findings) == 1
    assert ".atm-bd/demo/missing.txt: not found" in findings[0]


def test_invalid_skill_requirements_are_typed_and_optional(tmp_path):
    import pytest
    from atm_bd_types._native import _load_skill_requirements

    assert not _load_skill_requirements(str(tmp_path / "requires.toml"))["file"]
    (tmp_path / "requires.toml").write_text("[[file]\n")
    with pytest.raises(ValueError, match="REQUIREMENTS_INVALID:.*fix the skill's requires.toml"):
        _load_skill_requirements(str(tmp_path / "requires.toml"))


def test_missing_required_files_have_typed_errors_and_remedies(tmp_path):
    skill = tmp_path / ".claude/skills/demo"
    skill.mkdir(parents=True)
    entry = skill / "SKILL.md"
    entry.write_text("demo")
    (skill / "requires.toml").write_text(
        '[[file]]\npath = "docs/architecture.md"\nwhy = "Architecture routing"\n'
        '[[file]]\npath = ".claude/project/quality-policy.md"\nwhy = "Review policy"\n'
        'reference = "resources/quality-policy-reference.md"\n'
    )
    _record(tmp_path, {"demo": {".claude/skills/demo/SKILL.md": hashlib.sha256(b"demo").hexdigest()}})
    findings = lint_module.lint(tmp_path)
    assert any(
        f.startswith("REQUIREMENT_FILE_MISSING: demo: docs/architecture.md") and "add docs/architecture.md" in f
        for f in findings
    )
    assert any(
        "REQUIREMENT_FILE_MISSING: demo: .claude/project/quality-policy.md" in f and "quality-policy-reference.md" in f
        for f in findings
    )
    for path in ("docs/architecture.md", ".claude/project/quality-policy.md"):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("guidance")
    assert lint_module.lint(tmp_path) == []


def test_required_file_references_keep_lines_without_generic_reference_errors(tmp_path):
    paths = {}
    for harness in plugins.HARNESS_DIRS:
        rel = f"{harness}/agents/reviewer.md"
        file = tmp_path / rel
        file.parent.mkdir(parents=True)
        file.write_text("Read `docs/architecture.md`.\nRead `docs/architecture.md` again.\n")
        paths[rel] = (file, "demo")
    missing = [{"path": "docs/architecture.md", "remedy": "add docs/architecture.md"}]
    findings, count = lint_module._references(tmp_path, paths, missing=missing)
    assert count == 6 and len(findings) == 6
    assert all(f.startswith("REQUIREMENT_FILE_MISSING:\n") for f in findings)
    assert all("docs/architecture.md: not found; add docs/architecture.md" in f for f in findings)
    assert not any("REFERENCE_NOT_FOUND" in f for f in findings)
