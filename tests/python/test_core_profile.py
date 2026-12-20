"""The core default of each PhaseProfile method, driven with controlled bead, task and file inputs."""

from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import atm, cli, plugins
from atm_bd.profile import CoreProfile, context, launcher


class Plain(CoreProfile):
    """A profile that overrides nothing."""


def config(tmp_path: Path):
    return SimpleNamespace(
        phase="sample",
        team="test-team",
        phase_lead="lead",
        external_repo=None,
        plugin=SimpleNamespace(profile="plain", settings={}),
    )


@pytest.fixture
def scratch(tmp_path, monkeypatch):
    """A repo whose phase names the `plain` profile; atm commands are recorded."""
    files = tmp_path / "plain-package" / "assets"
    (files / "skills" / "plain").mkdir(parents=True)
    (files / "skills" / "plain" / "SKILL.md").write_text("---\nversion: 1.0\n---\nskill", encoding="utf-8")
    (files / "profile.toml").write_text('version = "1.0"\n')
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".atm-bd").mkdir()
    (repo / ".atm-bd" / "phase-sample.toml").write_text('phase = "sample"\n')
    cfg, sent = config(tmp_path), []
    monkeypatch.setenv("ATM_IDENTITY", "lead")
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    monkeypatch.chdir(repo)
    monkeypatch.setattr(plugins, "resolve", lambda _name, _repo: Plain())
    monkeypatch.setattr(plugins, "registry", lambda: {"plain": files})
    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kwargs: cfg)
    monkeypatch.setattr(cli.phase, "load_identity_for_stop", lambda *_: ("sample", "test-team"))
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(
        atm, "_run", lambda args, *_: sent.append(args) or subprocess.CompletedProcess(args, 0, "[]", "")
    )
    return SimpleNamespace(repo=repo, files=files, config=cfg, sent=sent)


def test_a_profile_overriding_nothing_installs_verifies_starts_and_stops(scratch, capsys, monkeypatch):
    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda _repo: "test")
    scripts = scratch.files / "skills" / "plain" / "scripts"
    scripts.mkdir()
    for name in ("task.close.py", "task.assign.py", "task.start.py", "cron.py"):
        (scripts / name).write_text(
            "TIMEOUT_MS = 2500\n" + ("CRON_TIMEOUT_MS = 30000\n" if name == "cron.py" else ""), encoding="utf-8"
        )
    for command in ("install plain", "verify --phase sample", "start --phase sample", "stop --phase sample"):
        assert cli.main(command.split()) == 0, capsys.readouterr().err
    installed = scratch.repo / ".claude" / "skills" / "plain" / "scripts"
    hooks = ("task.close", "task.assign", "task.start")
    assert [args[1:4] for args in scratch.sent[:3]] == [["hook", "register", hook] for hook in hooks]
    assert [args[args.index("--module") + 1] for args in scratch.sent[:3]] == [
        str(installed / f"{hook}.py") for hook in hooks
    ]
    cron = ["atm", "cron", "start", "plain", "--cron", "0 * * * * *", "--module", str(installed / "cron.py")]
    assert scratch.sent[3][: len(cron)] == cron and "--until-hook" in scratch.sent[3]
    assert scratch.sent[4][:4] == ["atm", "cron", "start", "queues-reminder"]
    assert scratch.sent[4][scratch.sent[4].index("--cron") + 1] == "0 */15 * * * *"
    assert Path(scratch.sent[4][scratch.sent[4].index("--module") + 1]).name == "queues_reminder.py"
    assert scratch.sent[5:] == [
        ["atm", "hook", "disable", "--phase", "sample"],
        ["atm", "cron", "end", "--phase", "sample"],
        ["atm", "cron", "end", "--phase", "sample-queues"],
    ]
    plain = Plain()
    assert plain.cron(None) == []  # type: ignore[arg-type]


def test_core_records_the_install_when_the_profile_installs_its_own_way(scratch, monkeypatch, capsys):
    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda _repo: "test")
    monkeypatch.setattr(Plain, "install", lambda _self, _ctx: [], raising=False)
    assert cli.main(["install", "plain"]) == 0, capsys.readouterr().err
    for harness in plugins.HARNESS_DIRS:
        assert (scratch.repo / harness / "skills/atm-beads/SKILL.md").is_file()
    assert not (scratch.repo / ".atm-bd" / "python").exists()
    assert cli.main(["verify", "--phase", "sample"]) == 0, capsys.readouterr().err


def test_default_session_context_points_at_the_installed_role_file(scratch):
    ctx = context("plain", scratch.repo, scratch.config, identity="alice")
    assert Plain().session_context(ctx, "dev") == []
    package = scratch.files
    (package / "roles").mkdir()
    (package / "roles" / "dev.md").write_text("directive", encoding="utf-8")
    (package / "roles.toml").write_text('[roles]\ndev = "roles/dev.md"\n', encoding="utf-8")
    assert not (scratch.repo / ".plain").exists()
    assert Plain().session_context(ctx, "dev") == [
        f"plain active on phase sample; read {(package / 'roles' / 'dev.md').resolve()}"
    ]
    assert Plain().session_context(ctx, "qa") == []


def test_core_registration_uses_router_only_when_declared(scratch, monkeypatch):
    scripts = scratch.repo / ".claude/skills/plain/scripts"
    scripts.mkdir(parents=True)
    (scripts / "task.close.py").write_text("")
    ctx = context("plain", scratch.repo, config(scratch.repo))
    manifest = scratch.files / "profile.toml"
    monkeypatch.setattr(plugins, "registry", lambda: {"plain": scratch.files})
    legacy = CoreProfile().start(ctx)
    assert len(legacy) == 2 and legacy[0][legacy[0].index("--module") + 1] == str(scripts / "task.close.py")
    manifest.write_text('[[routes]]\nhook="task.close"\n')
    routed = CoreProfile().start(ctx)
    assert len(routed) == 4
    assert all(cmd[cmd.index("--module") + 1] == str(launcher()) for cmd in routed[:3])
    assert Path(routed[3][routed[3].index("--module") + 1]).name == "queues_reminder.py"


@pytest.mark.records("ADR-ABD-0001")
def test_launcher_names_distinct_content_without_overwriting(tmp_path, monkeypatch):
    import hashlib

    from atm_bd import profile

    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    source = tmp_path / "source"
    source.mkdir()
    monkeypatch.setattr(profile, "__file__", str(source / "profile.py"))
    hook = source / "route_hook.py"
    helper = source / "skills/atm-beads/scripts/profile-python.py"
    helper.parent.mkdir(parents=True)
    helper.write_bytes(b"helper\n")
    first_data, second_data = b"first launcher\n", b"second launcher\n"
    hook.write_bytes(first_data)
    first = profile.launcher()
    assert first.parent.name == f"route_hook-{hashlib.sha256(first_data + helper.read_bytes()).hexdigest()[:12]}"
    assert first.name == "route_hook.py"
    assert first.with_name("profile-python.py").read_bytes() == helper.read_bytes()
    assert first.read_bytes() == first_data
    hook.write_bytes(second_data)
    second = profile.launcher()
    assert second.parent.name == f"route_hook-{hashlib.sha256(second_data + helper.read_bytes()).hexdigest()[:12]}"
    assert second != first and second.read_bytes() == second_data
    assert first.read_bytes() == first_data
    monkeypatch.setattr(profile.os, "replace", lambda *_: pytest.fail("existing launcher was replaced"))
    assert profile.launcher() == second
