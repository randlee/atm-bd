import tomllib

import pytest
from atm_bd import cli
from atm_bd.cron_errors import CommandFailure


@pytest.fixture(autouse=True)
def configured_beads(monkeypatch):
    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda _repo: "test")


def _old_skill(repo, version):
    skill = repo / ".claude/skills/demo/SKILL.md"
    skill.parent.mkdir(parents=True, exist_ok=True)
    skill.write_text(f"---\nversion: '{version}'\n---\n")


class Profile:
    def __init__(self):
        self.calls = []
        self.fail = False

    def install(self, ctx):
        self.calls.append(("install", ctx.argv))
        return self.result(ctx)

    def upgrade(self, ctx, *, from_version, to_version):
        self.calls.append(("upgrade", from_version, to_version, ctx.argv))
        return self.result(ctx)

    def result(self, ctx):
        if self.fail:
            (ctx.beads_repo / ".atm-bd" / "installed.toml").write_text("[atm-bd.plugins.demo]\nfiles = []\n")
            raise RuntimeError("hook failed")
        return ["first\nline", "second"]


@pytest.mark.parametrize(
    "old,incoming,expected", [(None, "1.1", "install"), ("1.0", "1.9", "install"), ("1.9", "2.0", "upgrade")]
)
def test_dispatch(tmp_path, monkeypatch, capsys, old, incoming, expected):
    root = tmp_path / "profile"
    root.mkdir()
    (root / "profile.toml").write_text(f'version = "{incoming}"\n')
    repo = tmp_path / "repo"
    record = repo / ".atm-bd" / "installed.toml"
    record.parent.mkdir(parents=True)
    if old:
        record.write_text(f'[atm-bd.plugins.demo]\nversion = "{old}"\n')
        _old_skill(repo, old)
    profile = Profile()
    monkeypatch.setattr(cli.plugins, "resolve", lambda _, _repo: profile)
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"demo": root})
    cli.install("demo", repo, ["--example"])
    assert len(profile.calls) == 1 and profile.calls[0][0] == expected
    assert profile.calls[0][-1] == ["--example"]
    assert tomllib.loads(record.read_text())["atm-bd"]["plugins"]["demo"]["version"] == incoming
    assert "first\nline\n\nsecond" in capsys.readouterr().out


@pytest.mark.parametrize(
    "old,incoming,code",
    [
        ("2.0", "1.0", "PROFILE_DOWNGRADE"),
        ("bad version", "1.0", "PROFILE_VERSION_INVALID"),
        ("1.0", "bad version", "PROFILE_VERSION_INVALID"),
    ],
)
def test_invalid_versions(tmp_path, monkeypatch, old, incoming, code):
    root = tmp_path / "profile"
    root.mkdir()
    (root / "profile.toml").write_text(f'version = "{incoming}"\n')
    record = tmp_path / ".atm-bd" / "installed.toml"
    record.parent.mkdir()
    original = f'[atm-bd.plugins.demo]\nversion = "{old}"\n'
    record.write_text(original)
    _old_skill(tmp_path, old)
    profile = Profile()
    monkeypatch.setattr(cli.plugins, "resolve", lambda _, _repo: profile)
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"demo": root})
    with pytest.raises(CommandFailure) as failure:
        cli.install("demo", tmp_path)
    assert str(failure.value).startswith(code + ":")
    assert (
        "Install profile version 2.0 or higher" if code == "PROFILE_DOWNGRADE" else "Correct the version in"
    ) in str(failure.value)
    assert "retry" in str(failure.value)
    assert not profile.calls and record.read_text() == original


def test_unversioned_and_failed_upgrade(tmp_path, monkeypatch, capsys):
    root = tmp_path / "profile"
    root.mkdir()
    manifest = root / "profile.toml"
    manifest.write_text('version = "2.0"\n')
    record = tmp_path / ".atm-bd" / "installed.toml"
    record.parent.mkdir()
    record.write_text("[atm-bd.plugins.demo]\nfiles = []\n")
    profile = Profile()
    monkeypatch.setattr(cli.plugins, "resolve", lambda _, _repo: profile)
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"demo": root})
    cli.install("demo", tmp_path)
    assert profile.calls[0][0] == "install" and "unknown" in capsys.readouterr().out
    original = record.read_bytes()
    _old_skill(tmp_path, "2.0")
    manifest.write_text('version = "3.0"\n')
    profile.fail = True
    with pytest.raises(RuntimeError, match="hook failed"):
        cli.install("demo", tmp_path)
    assert record.read_bytes() == original and capsys.readouterr().out == ""


def test_legacy_profile_falls_back_to_install_and_prints_no_instructions(tmp_path, monkeypatch, capsys):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/architecture.md").write_text("Architecture")
    root = tmp_path / "profile"
    root.mkdir()
    (root / "profile.toml").write_text('version = "2.0"\n')
    record = tmp_path / ".atm-bd" / "installed.toml"
    record.parent.mkdir()
    record.write_text('[atm-bd.plugins.demo]\nversion = "1.0"\n')
    _old_skill(tmp_path, "1.0")
    calls = []

    class Legacy:
        def install(self, ctx):
            calls.append(ctx.profile)
            return []

    monkeypatch.setattr(cli.plugins, "resolve", lambda _, _repo: Legacy())
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"demo": root})
    cli.install("demo", tmp_path)
    assert calls == ["demo"] and capsys.readouterr().out == ""
    assert tomllib.loads(record.read_text())["atm-bd"]["plugins"]["demo"]["version"] == "2.0"


def test_upgrade_reports_repository_implementation_override(tmp_path, monkeypatch, capsys):
    root = tmp_path / "profile"
    root.mkdir()
    (root / "profile.toml").write_text('version = "2.0"\n')
    repo = tmp_path / "repo"
    folder = repo / ".atm-bd" / "demo"
    folder.mkdir(parents=True)
    (folder / "demo.toml").write_text('implementation = "custom:Custom"\n')
    (repo / ".atm-bd" / "installed.toml").write_text('[atm-bd.plugins.demo]\nversion = "1.0"\n')
    _old_skill(repo, "1.0")
    monkeypatch.setattr(cli.plugins, "resolve", lambda _, _repo: Profile())
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"demo": root})
    cli.install("demo", repo)
    assert "override: custom:Custom" in capsys.readouterr().out
