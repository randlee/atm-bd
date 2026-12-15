from __future__ import annotations

import hashlib
import tomllib

import pytest
from atm_bd import plugins


@pytest.fixture
def layout(tmp_path, monkeypatch):
    source = tmp_path / "source"
    skill = source / "skills" / "demo"
    for name, text in {
        "SKILL.md": "---\nversion: 1.0\n---\nskill",
        "scripts/cron.py": "script",
        "templates/dev.md.j2": "template-v1",
        "direct.j2": "top-level",
        "formulas/flow.toml.j2": "formula",
        "resources/reference.md": "reference",
        "resources/user.local.toml": "do not install",
        "resources/quality-policy.md": "do not install",
    }.items():
        path = skill / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    (source / "resources").mkdir()
    (source / "resources/pour.md").write_text("pour")
    (source / "roles").mkdir()
    (source / "roles/dev.md").write_text("role")
    (source / "roles.toml").write_text('[roles]\ndev = "roles/dev.md"\n')
    (source / "profile.toml").write_text('version = "1.0"\n')
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(plugins, "registry", lambda: {"demo": source})
    return source, repo


def test_profile_data_installed_once_harness_entrypoints_and_checksums(layout):
    _, repo = layout
    plugins.install("demo", repo)
    data = repo / ".atm-bd/demo"
    for name in (
        "formulas/flow.toml.j2",
        "roles/dev.md",
        "templates/dev.md.j2",
        "templates/direct.j2",
        "resources/reference.md",
    ):
        assert (data / name).is_file()
    assert (data / "resources/pour.md").read_text() == "pour"
    for harness in plugins.HARNESS_DIRS:
        assert not (repo / harness / "skills/demo/resources/pour.md").exists()
        assert (repo / harness / "skills/demo/SKILL.md").is_file()
        assert (repo / harness / "skills/demo/scripts/cron.py").is_file()
        assert not (repo / harness / "skills/demo/resources/reference.md").exists()
        assert not (repo / harness / "skills/demo/templates").exists()
        assert not (repo / harness / "roles/dev.md").exists()
    assert not list(repo.rglob("*.local.*"))
    assert not list(repo.rglob("quality-policy.md"))
    manifest = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())["atm-bd"]["plugins"]["demo"]
    for name in (
        "formulas/flow.toml.j2",
        "roles/dev.md",
        "templates/dev.md.j2",
        "templates/direct.j2",
        "resources/reference.md",
    ):
        path = data / name
        assert manifest["sha256"][path.relative_to(repo).as_posix()] == hashlib.sha256(path.read_bytes()).hexdigest()


def test_reinstall_replaces_edited_profile_copy(layout):
    source, repo = layout
    plugins.install("demo", repo)
    path = repo / ".atm-bd/demo/roles/dev.md"
    path.write_text("local")
    (source / "roles/dev.md").write_text("role-v2")
    plugins.install("demo", repo)
    assert path.read_text() == "role-v2"


def test_migrate_legacy_files_only_if_recorded_hash_matches(layout):
    _, repo = layout
    import tomlkit

    first = repo / ".claude/roles/dev.md"
    second = repo / ".codex/roles/dev.md"
    for path in (first, second):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("old")
    digest = hashlib.sha256(b"old").hexdigest()
    second.write_text("locally edited")
    record = {
        "atm-bd": {
            "plugins": {
                "demo": {
                    "files": ["roles/dev.md"],
                    "sha256": {str(first.relative_to(repo)): digest, str(second.relative_to(repo)): digest},
                }
            }
        },
        "languages": {},
    }
    (repo / ".atm-bd").mkdir()
    (repo / ".atm-bd/installed.toml").write_text(tomlkit.dumps(record))
    plugins.install("demo", repo)
    assert not first.exists() and not second.exists()
    assert (repo / ".atm-bd/demo/roles/dev.md").read_text() == "role"
    plugins.install("demo", repo)
    assert not second.exists()


def test_installed_single_copy_data_can_be_tracked(layout):
    import subprocess

    _, repo = layout
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    plugins.install("demo", repo)
    subprocess.run(["git", "add", ".atm-bd", ".claude", ".codex", ".cursor"], cwd=repo, check=True)
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=repo, check=True, text=True, capture_output=True
    ).stdout.splitlines()
    for name in (
        "formulas/flow.toml.j2",
        "roles/dev.md",
        "templates/dev.md.j2",
        "templates/direct.j2",
        "resources/reference.md",
    ):
        assert f".atm-bd/demo/{name}" in tracked
    assert all("/skills/demo/templates/" not in path for path in tracked)
    assert ".atm-bd/python" not in tracked


def test_existing_policy_and_local_files_are_never_changed(layout):
    source, repo = layout
    skill = source / "skills/demo"
    (skill / "config.local.toml").write_text("incoming local")
    (skill / "quality-policy.md").write_text("incoming policy")
    for path in (repo / ".claude/skills/demo/config.local.toml", repo / ".claude/project/quality-policy.md"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"user content")
    plugins.install("demo", repo)
    assert (repo / ".claude/skills/demo/config.local.toml").read_bytes() == b"user content"
    assert (repo / ".claude/project/quality-policy.md").read_bytes() == b"user content"
    assert not (repo / ".atm-bd/demo/quality-policy.md").exists()


def test_legacy_file_without_trusted_hash_is_kept_on_each_reinstall(layout):
    import tomlkit

    _, repo = layout
    legacy = repo / ".claude/roles/dev.md"
    legacy.parent.mkdir(parents=True)
    legacy.write_text("unknown origin")
    record = {"atm-bd": {"plugins": {"demo": {"files": ["roles/dev.md"]}}}, "languages": {}}
    (repo / ".atm-bd").mkdir()
    (repo / ".atm-bd/installed.toml").write_text(tomlkit.dumps(record))
    plugins.install("demo", repo)
    assert not legacy.exists()
    plugins.install("demo", repo)
    assert not legacy.exists()


def test_quality_manager_without_policy_prints_named_warning(layout, capsys):
    source, repo = layout
    (source / "roles/quality-mgr.md").write_text("quality")
    (source / "roles.toml").write_text('[roles]\nqa = "roles/quality-mgr.md"\n')
    (source / "skills/demo/requires.toml").write_text(
        '[[file]]\npath = ".claude/project/quality-policy.md"\nwhy = "Review policy"\n'
    )
    plugins.install("demo", repo)
    assert ".claude/project/quality-policy.md" in capsys.readouterr().out
    assert not (repo / ".claude/project/quality-policy.md").exists()


def test_command_replaces_profile_and_shared_edits(layout, monkeypatch):
    from atm_bd import cli
    from atm_bd.profile import CoreProfile

    _, repo = layout
    monkeypatch.setattr(plugins, "resolve", lambda *_: CoreProfile())
    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda *_: "test")
    monkeypatch.setattr("atm_bd.session_start.install.install", lambda *_args, **_kwargs: None)
    assert cli.main(["install", "demo", "--repo", str(repo)]) == 0
    profile = repo / ".atm-bd/demo/roles/dev.md"
    shared = repo / ".atm-bd/atm-beads/templates/pr-create.md.j2"
    original = shared.read_bytes()
    profile.write_text("edited")
    shared.write_text("edited")
    assert cli.main(["install", "demo", "--repo", str(repo)]) == 0
    assert profile.read_text() == "role" and shared.read_bytes() == original
    assert cli.main(["install", "demo", "--repo", str(repo)]) == 0
    assert profile.read_text() == "role" and shared.read_bytes() == original


def test_edited_registry_is_not_rewritten_during_reinstall(layout, capsys):
    source, repo = layout
    (source / "agents").mkdir()
    (source / "agents/one.md").write_text("one")
    plugins.install("demo", repo)
    registry = repo / ".claude/agents/registry.yaml"
    registry.write_text(registry.read_text() + "custom: retained\n")
    (source / "agents/two.md").write_text("two")
    plugins.install("demo", repo)
    assert "custom: retained" in registry.read_text()
    assert "two" in registry.read_text()
    assert (repo / ".claude/agents/two.md").read_text() == "two"
