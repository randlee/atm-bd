"""Marketplace installation using only local Git repositories and a temporary HOME."""

import json
import subprocess
import tomllib

import pytest
from atm_bd import marketplace, plugins
from atm_bd.profile import CoreProfile
from atm_bd_types import ErrorId


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def populate(repo, version, skill):
    root = repo / "packages/sc-rust"
    (repo / ".claude-plugin").mkdir(exist_ok=True)
    (repo / ".claude-plugin/marketplace.json").write_text(
        json.dumps({"plugins": [{"name": "sc-rust", "source": "./packages/sc-rust"}]})
    )
    (root / "skills/rust").mkdir(parents=True, exist_ok=True)
    (root / "agents").mkdir(exist_ok=True)
    (root / "assets/sc-rust/quality-mgr").mkdir(parents=True, exist_ok=True)
    for file in (root / "skills/rust").glob("*.md"):
        file.unlink()
    (root / f"skills/rust/{skill}.md").write_text(f"skill {version}")
    (root / "agents/qa.md").write_text(f"agent {version}")
    (root / "assets/sc-rust/quality-mgr/quality-mgr.rust.md").write_text(f"role {version}")
    (root / "manifest.yaml").write_text(
        f"name: sc-rust\nversion: {version}\nartifacts:\n  skills:\n    - skills/rust/{skill}.md\n"
        "  agents:\n    - agents/qa.md\n  assets:\n    - assets/sc-rust/quality-mgr/quality-mgr.rust.md\n"
    )


@pytest.fixture
def environment(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    source = tmp_path / "source"
    source.mkdir()
    git(source, "init", "-b", "main")
    git(source, "config", "user.name", "Test")
    git(source, "config", "user.email", "test@example.test")
    populate(source, "1.0.0", "old")
    git(source, "add", ".")
    git(source, "commit", "-m", "first")
    first = git(source, "rev-parse", "HEAD")
    bare = tmp_path / "remote.git"
    git(tmp_path, "clone", "--bare", str(source), str(bare))
    monkeypatch.setattr(marketplace, "URL", bare.as_uri())
    plugin = tmp_path / "plugin"
    (plugin / "skills/example").mkdir(parents=True)
    (plugin / "skills/example/SKILL.md").write_text("profile")
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(plugins, "registry", lambda: {"example": plugin})
    monkeypatch.setattr(plugins, "resolve", lambda _name: CoreProfile())
    return {"home": home, "source": source, "bare": bare, "first": first, "plugin": plugin, "repo": repo}


def recorded(repo):
    return tomllib.loads((repo / ".atm-bd/installed.toml").read_text())


def test_install_latest_update_pin_and_stale_files(environment):
    env = environment
    repo = env["repo"]
    plugins.install("example", repo, rust=True)
    data = recorded(repo)["languages"]["rust"]
    assert (data["package"], data["version"], data["sha"], data["ref"]) == ("sc-rust", "1.0.0", env["first"], "main")
    assert data["url"] == env["bare"].as_uri()
    assert data["files"] == ["agents/qa.md", "assets/sc-rust/quality-mgr/quality-mgr.rust.md", "skills/rust/old.md"]
    for harness in plugins.HARNESS_DIRS:
        assert (repo / harness / "skills/rust/old.md").read_text() == "skill 1.0.0"
        assert (repo / harness / "assets/sc-rust/quality-mgr/quality-mgr.rust.md").read_text() == "role 1.0.0"
        (repo / harness / "skills/rust/user.md").write_text("user")
    source = env["source"]
    populate(source, "2.0.0", "new")
    git(source, "add", "-A")
    git(source, "commit", "-m", "second")
    second = git(source, "rev-parse", "HEAD")
    git(source, "push", env["bare"].as_uri(), "main")
    plugins.install("example", repo, rust=True)
    assert recorded(repo)["languages"]["rust"]["sha"] == second
    for harness in plugins.HARNESS_DIRS:
        assert not (repo / harness / "skills/rust/old.md").exists()
        assert (repo / harness / "skills/rust/new.md").read_text() == "skill 2.0.0"
        assert (repo / harness / "skills/rust/user.md").read_text() == "user"
    plugins.install("example", repo, rust=True, ref=env["first"])
    assert recorded(repo)["languages"]["rust"]["sha"] == env["first"]
    assert (repo / ".claude/skills/rust/old.md").is_file()
    assert not (repo / ".claude/skills/rust/new.md").exists()


def test_declared_language_installs_without_flag(environment):
    env = environment
    (env["plugin"] / "roles.toml").write_text('languages = ["rust"]\n')
    plugins.install("example", env["repo"])
    assert recorded(env["repo"])["languages"]["rust"]["package"] == "sc-rust"


def test_offline_uses_recorded_or_explicit_cached_sha(environment, monkeypatch, capsys):
    env = environment
    plugins.install("example", env["repo"], rust=True)
    monkeypatch.setattr(marketplace, "URL", (env["home"] / "missing.git").as_uri())
    plugins.install("example", env["repo"], rust=True)
    assert "Marketplace offline: using cached" in capsys.readouterr().out
    assert recorded(env["repo"])["languages"]["rust"]["sha"] == env["first"]
    other = env["home"] / "another-repo"
    other.mkdir()
    plugins.install("example", other, rust=True, ref=env["first"])
    assert recorded(other)["languages"]["rust"]["sha"] == env["first"]


def test_offline_without_cache_leaves_existing_files_untouched(environment, monkeypatch):
    env = environment
    repo = env["repo"]
    plugins.install("example", repo)
    record = (repo / ".atm-bd/installed.toml").read_bytes()
    profile = repo / ".claude/skills/example/SKILL.md"
    profile.write_text("keep")
    monkeypatch.setattr(marketplace, "URL", (env["home"] / "missing.git").as_uri())
    with pytest.raises(marketplace.MarketplaceError) as caught:
        plugins.install("example", repo, rust=True)
    assert caught.value.refusal.id == ErrorId.MARKETPLACE_UNAVAILABLE
    assert "Check network and authentication" in str(caught.value)
    assert (repo / ".atm-bd/installed.toml").read_bytes() == record
    assert profile.read_text() == "keep"


def test_unknown_language_refuses_before_writes(environment):
    env = environment
    (env["plugin"] / "roles.toml").write_text('languages = ["unknown"]\n')
    with pytest.raises(marketplace.MarketplaceError) as caught:
        plugins.install("example", env["repo"])
    assert caught.value.refusal.id == ErrorId.LANGUAGE_UNAVAILABLE
    assert not (env["repo"] / ".atm-bd/installed.toml").exists()
    assert not (env["repo"] / ".claude").exists()


def test_failure_after_copy_restores_installed_record(environment, monkeypatch):
    env = environment
    repo = env["repo"]
    plugins.install("example", repo)
    original = (repo / ".atm-bd/installed.toml").read_bytes()

    def fail(*args):
        raise OSError("controlled copy failure")

    monkeypatch.setattr(plugins, "_copy_language", fail)
    with pytest.raises(OSError, match="controlled copy failure"):
        plugins.install("example", repo, rust=True)
    assert (repo / ".atm-bd/installed.toml").read_bytes() == original


def test_malformed_manifest_refuses_before_repo_writes(environment):
    env = environment
    (env["source"] / "packages/sc-rust/manifest.yaml").write_text("name: sc-rust\nversion: 1.0.0\nartifacts: bad\n")
    git(env["source"], "add", ".")
    git(env["source"], "commit", "-m", "bad manifest")
    git(env["source"], "push", env["bare"].as_uri(), "main")
    with pytest.raises(marketplace.MarketplaceError) as caught:
        plugins.install("example", env["repo"], rust=True)
    assert caught.value.refusal.id == ErrorId.MARKETPLACE_INVALID
    assert "artifacts" in str(caught.value)
    assert not (env["repo"] / ".claude").exists()


def test_cli_rust_ref_and_core_base_role(environment, monkeypatch):
    from atm_bd import cli

    env = environment
    core = env["home"] / "core-roles"
    core.mkdir()
    (core / "quality-mgr.md").write_text("base qa")
    monkeypatch.setattr(plugins, "CORE_ROLES_DIR", core)
    monkeypatch.setattr("atm_bd.session_start.install.install", lambda *_args, **_kwargs: None)
    assert cli.main(["install", "example", "--repo", str(env["repo"]), "--rust", "--ref", env["first"]]) == 0
    assert (env["repo"] / ".atm-bd/base/qa-role.md").read_text() == "base qa"
    assert recorded(env["repo"])["languages"]["rust"]["ref"] == env["first"]


def test_language_stale_cleanup_preserves_other_plugin_files(environment, monkeypatch):
    env = environment
    repo = env["repo"]
    other = env["home"] / "other-plugin"
    (other / "skills/rust").mkdir(parents=True)
    (other / "skills/rust/old.md").write_text("owned by another plugin")
    monkeypatch.setattr(plugins, "registry", lambda: {"example": env["plugin"], "other": other})
    plugins.install("example", repo, rust=True)
    plugins.install("other", repo)
    populate(env["source"], "2.0.0", "new")
    git(env["source"], "add", "-A")
    git(env["source"], "commit", "-m", "second")
    git(env["source"], "push", env["bare"].as_uri(), "main")
    plugins.install("example", repo, rust=True)
    assert (repo / ".claude/skills/rust/old.md").read_text() == "owned by another plugin"


def test_manifest_path_escape_refuses_before_install(environment):
    env = environment
    (env["source"] / "packages/sc-rust/manifest.yaml").write_text(
        "name: sc-rust\nversion: 1.0.0\nartifacts:\n  skills:\n    - skills/../../escape.md\n"
    )
    git(env["source"], "add", ".")
    git(env["source"], "commit", "-m", "unsafe manifest")
    git(env["source"], "push", env["bare"].as_uri(), "main")
    with pytest.raises(marketplace.MarketplaceError) as caught:
        plugins.install("example", env["repo"], rust=True)
    assert caught.value.refusal.id == ErrorId.MARKETPLACE_INVALID
    assert "unsafe path" in str(caught.value)
    assert not (env["repo"] / ".claude").exists()


def test_reinstall_reports_each_edited_file_before_replacement(environment, monkeypatch, capsys):
    import hashlib

    env = environment
    repo = env["repo"]
    core = env["home"] / "core"
    core.mkdir()
    (core / "quality-mgr.md").write_text("base")
    monkeypatch.setattr(plugins, "CORE_ROLES_DIR", core)
    plugins.install("example", repo, rust=True)
    capsys.readouterr()
    profile = repo / ".claude/skills/example/SKILL.md"
    rust = repo / ".codex/agents/qa.md"
    base = repo / ".atm-bd/base/qa-role.md"
    profile.write_text("locally edited profile")
    rust.write_text("locally edited rust")
    base.write_text("locally edited base")
    before_copy = []
    original_copy = plugins._copy_assets

    def check_notice(*args, **kwargs):
        before_copy.append(capsys.readouterr().out)
        return original_copy(*args, **kwargs)

    monkeypatch.setattr(plugins, "_copy_assets", check_notice)
    plugins.install("example", repo, rust=True)
    notice = "".join(before_copy)
    for path in (profile, rust, base):
        relative = path.relative_to(repo).as_posix()
        assert f"{relative} was edited locally; replaced. Put repo-specific rules in quality-policy.md." in notice
    assert notice.count("was edited locally; replaced.") == 3
    assert profile.read_text() == "profile" and rust.read_text() == "agent 1.0.0" and base.read_text() == "base"
    document = recorded(repo)
    profile_hashes = document["atm-bd"]["plugins"]["example"]["sha256"]
    rust_hashes = document["languages"]["rust"]["sha256"]
    assert profile_hashes[".claude/skills/example/SKILL.md"] == hashlib.sha256(b"profile").hexdigest()
    assert profile_hashes[".atm-bd/base/qa-role.md"] == hashlib.sha256(b"base").hexdigest()
    assert rust_hashes[".codex/agents/qa.md"] == hashlib.sha256(b"agent 1.0.0").hexdigest()
    assert len(rust_hashes) == len(document["languages"]["rust"]["files"]) * 3


def test_ref_without_selected_language_is_typed_and_actionable(environment):
    env = environment
    with pytest.raises(marketplace.MarketplaceError) as caught:
        plugins.install("example", env["repo"], ref="main")
    assert caught.value.refusal.id == ErrorId.LANGUAGE_UNAVAILABLE
    assert str(caught.value) == (
        "LANGUAGE_UNAVAILABLE: reason=--ref requires --rust or a profile with a declared language. "
        "Pass --rust or remove --ref and retry."
    )
    assert not (env["repo"] / ".atm-bd").exists()


def test_ref_with_declared_language_is_accepted(environment):
    env = environment
    (env["plugin"] / "roles.toml").write_text('languages = ["rust"]\n')
    plugins.install("example", env["repo"], ref="main")
    assert recorded(env["repo"])["languages"]["rust"]["sha"] == env["first"]


def test_nonexistent_ref_has_ref_specific_remedy(environment):
    env = environment
    with pytest.raises(marketplace.MarketplaceError) as caught:
        plugins.install("example", env["repo"], rust=True, ref="misspelled")
    assert caught.value.refusal.id == ErrorId.MARKETPLACE_UNAVAILABLE
    assert str(caught.value) == (
        f"MARKETPLACE_UNAVAILABLE: reason=ref 'misspelled' not found in {env['bare'].as_uri()}. "
        "Check the ref and retry."
    )
    assert not (env["repo"] / ".atm-bd").exists()


def test_network_refusal_states_reason_once(environment, monkeypatch):
    def unavailable(*args):
        raise OSError("network unavailable")

    monkeypatch.setattr(marketplace, "_clone", unavailable)
    with pytest.raises(marketplace.MarketplaceError) as caught:
        plugins.install("example", environment["repo"], rust=True)
    assert str(caught.value) == (
        "MARKETPLACE_UNAVAILABLE: reason=Cannot fetch sc-rust at main: network unavailable. "
        "Check network and authentication, or pass --ref for an already cached commit and retry."
    )
