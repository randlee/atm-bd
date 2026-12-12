import subprocess

import pytest
from atm_bd import cli, repo_config
from atm_bd_types import ErrorId


class Profile:
    def install(self, ctx):
        assert repo_config.repo_config(ctx.beads_repo).bead_prefix == "sand"
        return []


def setup_profile(tmp_path, monkeypatch):
    profile = tmp_path / "profile"
    profile.mkdir()
    (profile / "profile.toml").write_text('version = "1.0"\n')
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"demo": profile})
    monkeypatch.setattr(cli.plugins, "resolve", lambda _: Profile())
    return repo


def test_install_records_config_and_exposes_typed_accessor(tmp_path, monkeypatch):
    repo = setup_profile(tmp_path, monkeypatch)
    calls = []

    def command(args, **kwargs):
        calls.append((args, kwargs["cwd"]))
        return subprocess.CompletedProcess(args, 0, "sand\n", "")

    monkeypatch.setattr(repo_config.subprocess, "run", command)
    cli.install("demo", repo)
    config = repo_config.repo_config(repo)
    assert calls == [(["bd", "config", "get", "issue_prefix"], repo)]
    assert config.bead_prefix == "sand"


def test_install_missing_prefix_refuses_before_profile_and_preserves_record(tmp_path, monkeypatch):
    repo = setup_profile(tmp_path, monkeypatch)
    record = repo / ".atm-bd" / "installed.toml"
    record.parent.mkdir()
    original = '[atm-bd]\nversion = "0.1"\n'
    record.write_text(original)
    monkeypatch.setattr(repo_config.subprocess, "run", lambda args, **kw: subprocess.CompletedProcess(args, 0, "", ""))
    with pytest.raises(repo_config.RepoConfigFailure) as caught:
        cli.install("demo", repo)
    assert caught.value.refusal.id == ErrorId.PHASE_BEADS_INVALID
    assert "bd config get issue_prefix" in str(caught.value)
    assert "bd config set issue_prefix <prefix>" in str(caught.value)
    assert record.read_text() == original
