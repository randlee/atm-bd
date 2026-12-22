import tomllib

import pytest
from atm_bd import bd, cli
from atm_bd.command import CommandFailed, Err, Ok, Output


class Profile:
    def install(self, ctx):
        return []


def setup_profile(tmp_path, monkeypatch):
    profile = tmp_path / "profile"
    profile.mkdir()
    (profile / "profile.toml").write_text('version = "1.0"\n')
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"demo": profile})
    monkeypatch.setattr(cli.plugins, "resolve", lambda _, _repo: Profile())
    return repo


def test_install_records_bead_prefix(tmp_path, monkeypatch):
    repo = setup_profile(tmp_path, monkeypatch)
    calls = []

    def command(args, *_, **kwargs):
        calls.append((args, kwargs["cwd"]))
        return Ok(Output(0, "sand\n"))

    monkeypatch.setattr(bd.command, "run_result", command)
    cli.install("demo", repo)
    assert calls == [(["bd", "config", "get", "issue_prefix"], repo)]
    record = tomllib.loads((repo / ".atm-bd" / "installed.toml").read_text())
    assert record["atm-bd"]["bead_prefix"] == "sand"


@pytest.mark.parametrize("failure", ["missing_bd", "missing_db", "empty_prefix"])
def test_install_missing_prefix_reports_info_and_continues(tmp_path, monkeypatch, capsys, failure):
    repo = setup_profile(tmp_path, monkeypatch)
    record = repo / ".atm-bd" / "installed.toml"
    record.parent.mkdir()
    record.write_text('[atm-bd]\nversion = "0.1"\nbead_prefix = "stale"\n')

    def command(args, *_, **kwargs):
        if failure == "missing_bd":
            return Err(CommandFailed("command_failed", tuple(args), 127, "bd not found", ""))
        if failure == "missing_db":
            return Err(CommandFailed("command_failed", tuple(args), 1, "no beads database found", ""))
        return Ok(Output(0, ""))

    monkeypatch.setattr(bd.command, "run_result", command)
    cli.install("demo", repo)
    notice = capsys.readouterr().out
    assert "INFO BEAD_PREFIX_UNAVAILABLE:" in notice
    assert {
        "missing_bd": "bd not found",
        "missing_db": "no beads database found",
        "empty_prefix": "issue prefix is missing",
    }[failure] in notice
    assert "ask the lead; never run bd init against the shared beads server" in notice
    installed = tomllib.loads(record.read_text())
    assert "bead_prefix" not in installed["atm-bd"]
    assert installed["atm-bd"]["plugins"]["demo"]["version"] == "1.0"
