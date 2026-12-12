import json
import subprocess

import pytest
from atm_bd import cli, cron_collect, repo_config
from atm_bd.cron_errors import CronFailure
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


@pytest.mark.parametrize(
    "members, expected",
    [
        ([{"name": "a", "agent_type": "qa"}], ["a"]),
        ([{"name": "a", "agent_type": "qa"}, {"name": "b", "agent_type": "qa"}], ["a", "b"]),
    ],
)
def test_members_with_role(monkeypatch, members, expected):
    calls = []

    def command(args, repo, **kwargs):
        calls.append(args)
        return json.dumps({"members": members})

    monkeypatch.setattr(cron_collect, "_command", command)
    assert cron_collect.members_with_role("team", "qa") == expected
    assert calls == [["atm", "members", "--team", "team", "--json"]]


def test_missing_role_is_typed_refusal_with_remedy(monkeypatch):
    monkeypatch.setattr(
        cron_collect, "_command", lambda *a, **kw: json.dumps({"members": [{"name": "a", "agent_type": "dev"}]})
    )
    with pytest.raises(CronFailure) as caught:
        cron_collect.members_with_role("team", "qa")
    assert caught.value.refusal.id == ErrorId.ATM_UNAVAILABLE
    assert "qa" in str(caught.value) and "add a member with role qa" in str(caught.value)
