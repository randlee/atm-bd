"""Deterministic tests for phase start/stop ordering and ATM caller context."""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import atm_bd_lite
import pytest
from atm_bd import COMMAND_TIMEOUT_SECONDS, START_STOP_COMMAND_TIMEOUT_SECONDS, atm, cli, command, phase
from atm_bd_types import ErrorId, Finding, Hook, PhaseConfig, Refusal, load_phase_config


@pytest.fixture(autouse=True)
def start_caller(monkeypatch, request):
    monkeypatch.setenv("ATM_IDENTITY", "phase-lead")
    if "team_role_read" not in request.node.name:
        monkeypatch.setattr(atm, "read_team_roles", lambda *_, **__: {"phase-lead": "lead", "lead": "lead"})


def config(tmp_path: Path, *, external_repo: str | None = None):
    return SimpleNamespace(
        phase="sample",
        team="test-team",
        phase_lead="phase-lead",
        external_repo=external_repo,
        hooks=[SimpleNamespace(name=Hook.TASK_ASSIGN, module="plugin.assign", timeout_ms=2500)],
        cron=[
            SimpleNamespace(name="sample", expression="0 * * * * *", module="plugin.cron", stop="atm cron stop sample")
        ],
        plugin=SimpleNamespace(
            profile=SimpleNamespace(package="plugin", class_name="PhaseProfile"), settings={"flag": True}
        ),
    )


def successful(*_args, **_kwargs):
    return subprocess.CompletedProcess([], 0, "[]", "")


def test_atm_operations_use_team_scope_and_no_identity_messages(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(atm, "_module_path", lambda _module, _cwd=None, _profile_package=None: tmp_path / "module.py")
    monkeypatch.setattr(
        atm, "_run", lambda args, team, phase, cwd: calls.append((args, team, phase, cwd)) or successful()
    )
    assert atm.register_hook("test-team", "sample", "task.assign", "plugin.assign", tmp_path) is None
    assert (
        atm.start_cron("test-team", "sample", "sample", "0 * * * * *", "plugin.cron", "atm cron stop sample", tmp_path)
        is None
    )
    assert atm.disable_phase("test-team", "sample", tmp_path) is None
    assert len(calls) == 4
    assert calls[0][0][:4] == ["atm", "hook", "register", "task.assign"]
    assert str(tmp_path / "module.py") in calls[0][0]
    assert calls[1][0][:4] == ["atm", "cron", "start", "sample"]
    assert '{"stop":"atm cron stop sample"}' in calls[1][0]
    assert calls[2][0] == ["atm", "hook", "disable", "--phase", "sample"]
    assert calls[3][0] == ["atm", "cron", "end", "--phase", "sample"]
    assert all(call[1:3] == ("test-team", "sample") for call in calls)


def test_registration_error_is_idempotent_when_existing_row_matches(tmp_path, monkeypatch):
    monkeypatch.setattr(atm, "_module_path", lambda _module, _cwd=None, _profile_package=None: tmp_path / "module.py")

    def run(args, *_):
        if args[1:3] == ["hook", "register"]:
            return subprocess.CompletedProcess(args, 1, "", "already registered")
        return subprocess.CompletedProcess(
            args,
            0,
            json.dumps(
                [
                    {
                        "team": "test-team",
                        "phase": "sample",
                        "hook": "task.assign",
                        "active": True,
                        "module_path": str(tmp_path / "module.py"),
                        "cwd": str(tmp_path.resolve()),
                        "timeout_ms": 9999,
                    }
                ]
            ),
            "",
        )

    monkeypatch.setattr(atm, "_run", run)
    assert atm.register_hook("test-team", "sample", "task.assign", "plugin.assign", tmp_path) is None


def test_cron_start_error_is_idempotent_when_existing_row_matches(tmp_path, monkeypatch):
    monkeypatch.setattr(atm, "_module_path", lambda _module, _cwd=None, _profile_package=None: tmp_path / "module.py")

    def run(args, *_):
        if args[1:3] == ["cron", "start"]:
            return subprocess.CompletedProcess(args, 1, "", "already running")
        return subprocess.CompletedProcess(
            args,
            0,
            json.dumps(
                [
                    {
                        "team": "test-team",
                        "phase": "sample",
                        "name": "sample",
                        "active": True,
                        "module_path": str(tmp_path / "module.py"),
                        "cwd": str(tmp_path.resolve()),
                        "cron_expr": "0 * * * * *",
                        "custom": {"stop": "atm cron stop sample"},
                    }
                ]
            ),
            "",
        )

    monkeypatch.setattr(atm, "_run", run)
    assert (
        atm.start_cron("test-team", "sample", "sample", "0 * * * * *", "plugin.cron", "atm cron stop sample", tmp_path)
        is None
    )


def test_stop_tolerates_already_inactive_registration(tmp_path, monkeypatch):
    calls = []

    def run(args, *_):
        calls.append(args)
        if args[1:3] in (["hook", "list"], ["cron", "list"]):
            return subprocess.CompletedProcess(args, 0, "[]", "")
        return subprocess.CompletedProcess(args, 1, "", "irrelevant wording")

    monkeypatch.setattr(atm, "_run", run)
    assert atm.disable_phase("team", "sample", tmp_path) is None
    assert len(calls) == 4
    assert calls[1][1:3] == ["hook", "list"]
    assert calls[3][1:3] == ["cron", "list"]


def test_stop_reports_failed_disable_when_active_rows_remain(tmp_path, monkeypatch):
    def run(args, *_):
        if args[1:3] == ["hook", "list"]:
            return subprocess.CompletedProcess(args, 0, '[{"team":"team","active":true}]', "")
        return subprocess.CompletedProcess(args, 1, "", "failed")

    monkeypatch.setattr(atm, "_run", run)
    refusal = atm.disable_phase("team", "sample", tmp_path)
    assert isinstance(refusal, Refusal)
    assert refusal is not None
    assert refusal.id == ErrorId.ATM_UNAVAILABLE


def test_command_runner_uses_caller_timeout_and_error_id(tmp_path):
    observed = {}

    def runner(args, **kwargs):
        observed.update(kwargs)
        raise subprocess.TimeoutExpired(args, kwargs["timeout"])

    refusal = command.run(
        ["bd", "list"],
        cwd=tmp_path,
        phase="sample",
        error_id=ErrorId.PHASE_BEADS_INVALID,
        timeout=START_STOP_COMMAND_TIMEOUT_SECONDS,
        runner=runner,
    )
    assert isinstance(refusal, Refusal)
    assert cast(Refusal, refusal).id == ErrorId.PHASE_BEADS_INVALID
    assert observed["timeout"] == START_STOP_COMMAND_TIMEOUT_SECONDS
    assert COMMAND_TIMEOUT_SECONDS == 2.5


def test_installed_record_version_gate_and_override(tmp_path, monkeypatch):
    installed = tmp_path / ".atm-bd" / "installed.toml"
    installed.parent.mkdir()
    installed.write_text('["atm-bd"]\nversion = "0.21.0"\n', encoding="utf-8")
    monkeypatch.setattr("atm_bd.__version__", "0.23.0")
    with pytest.raises(RuntimeError, match=ErrorId.ATM_BD_VERSION_MISMATCH.name) as error:
        cli._check_installed_version(tmp_path, override=False)
    assert str(error.value) == (
        "ATM_BD_VERSION_MISMATCH: This repo's atm-bd record is 0.21.0, but the machine "
        f"has 0.23.0. Run `atm-bd install <plugin> --repo {tmp_path.resolve()}`."
    )
    cli._check_installed_version(tmp_path, override=True)
    installed.write_text('["atm-bd"]\nversion = "0.23.0"\n', encoding="utf-8")
    cli._check_installed_version(tmp_path, override=False)


def test_missing_install_record_refuses_with_actionable_version_context(tmp_path, monkeypatch):
    monkeypatch.setattr("atm_bd.__version__", "0.23.0")
    with pytest.raises(RuntimeError, match=ErrorId.ATM_BD_VERSION_MISMATCH.name) as error:
        cli._check_installed_version(tmp_path, override=False)
    assert str(error.value) == (
        "ATM_BD_VERSION_MISMATCH: This repo's atm-bd record is missing, but the machine "
        f"has 0.23.0. Run `atm-bd install <plugin> --repo {tmp_path.resolve()}`."
    )


def test_version_mismatch_remedy_uses_plugin_and_repo_from_phase_config(tmp_path, monkeypatch):
    repo = tmp_path / "repo with spaces"
    installed = repo / ".atm-bd" / "installed.toml"
    installed.parent.mkdir(parents=True)
    installed.write_text('["atm-bd"]\nversion = "0.21.0"\n', encoding="utf-8")
    cfg = config(repo)
    cfg.plugin.profile.package = "atm_bd_lite"
    monkeypatch.setattr(cli.phase, "load", lambda *_: cfg)
    monkeypatch.setattr(atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr("atm_bd.__version__", "0.23.0")

    with pytest.raises(cli.CommandFailure) as error:
        cli.start("sample", cwd=repo)

    assert str(error.value) == (
        "ATM_BD_VERSION_MISMATCH: This repo's atm-bd record is 0.21.0, but the machine "
        "has 0.23.0. Run `atm-bd install atm-bd-lite --repo "
        f"{shlex.quote(str(repo.resolve()))}`."
    )


def test_start_unknown_machine_version_refuses_when_record_exists(tmp_path, monkeypatch):
    path = tmp_path / ".atm-bd" / "installed.toml"
    path.parent.mkdir()
    path.write_text('["atm-bd"]\nversion = "0.21.0"\n', encoding="utf-8")
    monkeypatch.setattr("atm_bd.__version__", None)
    with pytest.raises(RuntimeError, match=ErrorId.ATM_BD_VERSION_MISMATCH.name):
        cli._check_installed_version(tmp_path, override=False)


def test_start_performs_checks_and_plugin_validation_before_changes(tmp_path, monkeypatch):
    events, cfg = [], config(tmp_path)
    profile = SimpleNamespace(
        validate=lambda ctx: events.append(("validate", ctx)) or [],
        start=lambda ctx: events.append(("plugin-start", ctx)),
        stop=lambda ctx: None,
    )
    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kwargs: cfg)
    monkeypatch.setattr(cli, "_check_installed_version", lambda *args, **kwargs: events.append("version"))
    monkeypatch.setattr(cli, "_record_installed_python", lambda *_: events.append("record-python"))
    monkeypatch.setattr(cli.atm, "validate_phase", lambda *_: None)
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli, "_validate_beads", lambda *args: None)
    monkeypatch.setattr(cli, "_load_profile", lambda *_: SimpleNamespace(config=cfg, profile=profile, context=object()))
    monkeypatch.setattr(cli.atm, "register_phase", lambda *args: events.append("register"))
    cli.start("sample", cwd=tmp_path)
    assert [event if isinstance(event, str) else event[0] for event in events] == [
        "version",
        "validate",
        "plugin-start",
        "record-python",
        "register",
    ]


def test_start_twice_is_idempotent_at_lifecycle_boundary(tmp_path, monkeypatch):
    cfg, events = config(tmp_path), []
    profile = SimpleNamespace(
        validate=lambda _ctx: [], start=lambda _ctx: events.append("start"), stop=lambda _ctx: events.append("cleanup")
    )
    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kwargs: cfg)
    monkeypatch.setattr(cli, "_check_installed_version", lambda *args, **kwargs: None)
    monkeypatch.setattr(cli, "_record_installed_python", lambda *_: None)
    monkeypatch.setattr(cli.atm, "validate_phase", lambda *_: None)
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli, "_validate_beads", lambda *_: None)
    monkeypatch.setattr(cli, "_load_profile", lambda *_: SimpleNamespace(config=cfg, profile=profile, context=object()))
    monkeypatch.setattr(cli.atm, "register_phase", lambda *_: None)
    cli.start("sample", cwd=tmp_path)
    cli.start("sample", cwd=tmp_path)
    assert events == ["start", "start"]


def test_start_override_without_install_record_returns_typed_install_remedy(tmp_path, monkeypatch):
    cfg, events = config(tmp_path), []
    profile = SimpleNamespace(
        validate=lambda _ctx: [],
        start=lambda _ctx: events.append("plugin-start"),
        stop=lambda _ctx: events.append("plugin-stop"),
    )
    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kwargs: cfg)
    monkeypatch.setattr(
        cli,
        "_check_installed_version",
        lambda _repo, *, override, plugin_name: None,
    )
    monkeypatch.setattr(cli.atm, "validate_phase", lambda *_: None)
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli, "_validate_beads", lambda *_: None)
    monkeypatch.setattr(cli, "_load_profile", lambda *_: SimpleNamespace(config=cfg, profile=profile, context=object()))
    monkeypatch.setattr(cli.atm, "register_phase", lambda *_: events.append("register"))

    with pytest.raises(RuntimeError, match=ErrorId.PHASE_CONFIG_INVALID.name) as error:
        cli.start("sample", cwd=tmp_path, override=True)

    assert "run `atm-bd install`" in str(error.value)
    assert str(error.value).count("atm-bd install") == 1
    assert events == ["plugin-start", "plugin-stop"]


def test_failed_registration_restores_installed_record_bytes(tmp_path, monkeypatch):
    cfg, events = config(tmp_path), []
    path = tmp_path / ".atm-bd" / "installed.toml"
    path.parent.mkdir()
    original = b'[atm-bd]\nversion = "0.23.0"\n'
    path.write_bytes(original)
    profile = SimpleNamespace(
        validate=lambda _ctx: [],
        start=lambda _ctx: events.append("plugin-start"),
        stop=lambda _ctx: events.append("plugin-stop"),
    )
    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kwargs: cfg)
    monkeypatch.setattr(cli, "_check_installed_version", lambda *_repo, **_kwargs: None)
    monkeypatch.setattr(cli.atm, "validate_phase", lambda *_: None)
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli, "_validate_beads", lambda *_: None)
    monkeypatch.setattr(cli, "_load_profile", lambda *_: SimpleNamespace(config=cfg, profile=profile, context=object()))
    monkeypatch.setattr(
        cli.atm,
        "register_phase",
        lambda *_: Refusal(ErrorId.ATM_UNAVAILABLE, reason="registration failed"),
    )
    monkeypatch.setattr(cli.atm, "disable_phase", lambda *_: None)

    with pytest.raises(RuntimeError, match=ErrorId.ATM_UNAVAILABLE.name):
        cli.start("sample", cwd=tmp_path)

    assert events == ["plugin-start", "plugin-stop"]
    assert path.read_bytes() == original
    assert not (path.parent / "python").exists()


def test_record_installed_python_with_missing_atm_bd_table_returns_typed_remedy(tmp_path):
    path = tmp_path / ".atm-bd" / "installed.toml"
    path.parent.mkdir()
    path.write_text('[extension]\nversion = "1"\n', encoding="utf-8")

    with pytest.raises(RuntimeError, match=ErrorId.PHASE_CONFIG_INVALID.name) as error:
        cli._record_installed_python(tmp_path)

    assert "run `atm-bd install`" in str(error.value)


def test_nonblocking_findings_are_printed_and_do_not_block_start(tmp_path, monkeypatch, capsys):
    events, cfg = [], config(tmp_path)
    cfg.plugin.profile.package = "atm_bd_lite"
    profile = SimpleNamespace(
        validate=lambda _ctx: [Finding("info", False)],
        start=lambda _ctx: events.append("start"),
        stop=lambda _ctx: None,
    )
    monkeypatch.setattr(cli.phase, "load", lambda *_: cfg)
    monkeypatch.setattr(cli, "_check_installed_version", lambda *args, **kwargs: None)
    monkeypatch.setattr(cli, "_record_installed_python", lambda *_: None)
    monkeypatch.setattr(cli.atm, "validate_phase", lambda *_: None)
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli.plugins, "role_table", lambda *_: {"qa": "quality-mgr"})
    monkeypatch.setattr(cli.atm, "read_team_roles", lambda *_, **__: {"phase-lead": "dev"})
    monkeypatch.setattr(cli, "_validate_beads", lambda *_: None)
    monkeypatch.setattr(cli, "_load_profile", lambda *_: SimpleNamespace(config=cfg, profile=profile, context=object()))
    monkeypatch.setattr(cli.atm, "register_phase", lambda *_: None)
    cli.start("sample", cwd=tmp_path)
    assert events == ["start"]
    assert capsys.readouterr().err == (
        "Finding info (blocking=false)\n"
        "Finding ROSTER_ROLE_MISSING: team test-team has no member with agent_type qa, "
        "required for profile role quality-mgr. Add a team member with agent_type qa. (blocking=false)\n"
        "Finding ROSTER_ROLE_MISMATCH: planned lead phase-lead has agent_type dev. "
        "Set phase-lead's agent_type to lead or update the planned lead. (blocking=false)\n"
    )


def test_start_roster_read_failure_warns_once_and_does_not_block(tmp_path, monkeypatch, capsys):
    cfg, events = config(tmp_path), []
    profile = SimpleNamespace(
        validate=lambda _ctx: [],
        start=lambda _ctx: events.append("start"),
        stop=lambda _ctx: None,
    )
    monkeypatch.setattr(cli.phase, "load", lambda *_: cfg)
    monkeypatch.setattr(cli, "_check_installed_version", lambda *args, **kwargs: None)
    monkeypatch.setattr(cli, "_record_installed_python", lambda *_: None)
    monkeypatch.setattr(cli.atm, "validate_phase", lambda *_: None)
    monkeypatch.setattr(
        cli.atm,
        "read_team_roles",
        lambda *_, **__: Refusal(ErrorId.ATM_UNAVAILABLE, reason="daemon unavailable"),
    )
    monkeypatch.setattr(cli.plugins, "role_table", lambda *_: {})
    monkeypatch.setattr(cli, "_validate_beads", lambda *_: None)
    monkeypatch.setattr(cli, "_load_profile", lambda *_: SimpleNamespace(config=cfg, profile=profile, context=object()))
    monkeypatch.setattr(cli.atm, "register_phase", lambda *_: None)

    cli.start("sample", cwd=tmp_path)

    assert events == ["start"]
    assert capsys.readouterr().err == (
        "Finding roster check skipped: ATM_UNAVAILABLE: reason=daemon unavailable (blocking=false)\n"
    )


def test_roster_check_warns_for_every_role_table_agent_type_without_a_member() -> None:
    findings = atm.validate_roster(
        "test-team",
        {"alice": "dev"},
        {"qa": "quality-mgr", "dev": "dev"},
        {},
    )
    assert [str(finding.id) for finding in findings] == [
        (
            "ROSTER_ROLE_MISSING: team test-team has no member with agent_type qa, "
            "required for profile role quality-mgr. Add a team member with agent_type qa."
        )
    ]
    assert [finding.blocking for finding in findings] == [False]


def test_roster_check_skips_phase_lead_role_entry() -> None:
    findings = atm.validate_roster(
        "test-team",
        {"alice": "lead"},
        {"phase-lead": "phase-lead.atm-bd.md", "qa": "quality-mgr"},
        {},
    )
    assert [str(finding.id) for finding in findings] == [
        (
            "ROSTER_ROLE_MISSING: team test-team has no member with agent_type qa, "
            "required for profile role quality-mgr. Add a team member with agent_type qa."
        )
    ]


def test_team_role_read_uses_explicit_team_and_phase_lead_identity(tmp_path, monkeypatch):
    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs["env"]))
        return subprocess.CompletedProcess(args, 0, '{"members":[]}', "")

    monkeypatch.delenv("ATM_IDENTITY", raising=False)
    result = atm.read_team_roles("test-team", "sample", tmp_path, runner=run, identity="phase-lead")

    assert result == {}
    assert calls[0][0] == ["atm", "members", "--team", "test-team", "--json"]
    assert calls[0][1]["ATM_IDENTITY"] == "phase-lead"


def test_broken_role_manifest_is_a_nonblocking_warning_with_file_and_reason(tmp_path, monkeypatch):
    cfg = config(tmp_path)
    cfg.plugin.profile.package = "atm_bd_lite"
    manifest = tmp_path / "roles.toml"
    monkeypatch.setattr(cli.plugins, "role_manifest_path", lambda *_: manifest)
    monkeypatch.setattr(cli.plugins, "role_table", lambda *_: (_ for _ in ()).throw(ValueError("invalid TOML")))

    findings = cli._profile_roster_findings(cfg, {"phase-lead": "lead"})

    assert len(findings) == 1
    assert str(findings[0].id) == (
        f"ROSTER_ROLE_TABLE_UNAVAILABLE: {manifest} could not be read: invalid TOML. "
        f"Fix or restore {manifest}, then retry atm-bd start."
    )
    assert findings[0].blocking is False


def test_missing_role_manifest_is_a_nonblocking_warning_with_file_and_reason(tmp_path, monkeypatch):
    cfg = config(tmp_path)
    cfg.plugin.profile.package = "atm_bd_lite"
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"atm-bd-lite": tmp_path})

    findings = cli._profile_roster_findings(cfg, {"phase-lead": "lead"})

    assert len(findings) == 1
    assert str(findings[0].id) == (
        f"ROSTER_ROLE_TABLE_UNAVAILABLE: {tmp_path / 'skills' / 'atm-bd-lite' / 'roles.toml'} "
        f"could not be read: roles.toml is missing. Fix or restore "
        f"{tmp_path / 'skills' / 'atm-bd-lite' / 'roles.toml'}, then retry atm-bd start."
    )
    assert findings[0].blocking is False


def test_builtin_profile_role_table_is_read_from_its_roles_manifest() -> None:
    assert cli.plugins.role_table("atm-bd-lite") == {"qa": "roles/quality-mgr.atm-bd.md"}


def test_roster_check_warns_for_wrong_planned_holder_types_and_missing_architect() -> None:
    findings = atm.validate_roster(
        "test-team",
        {"alice": "dev"},
        {},
        {"lead": "alice", "architect": "bea"},
    )
    assert [str(finding.id) for finding in findings] == [
        (
            "ROSTER_ROLE_HOLDER_MISSING: planned architect bea is not a member of team test-team. "
            "Add bea to the team or update the planned architect."
        ),
        (
            "ROSTER_ROLE_MISMATCH: planned lead alice has agent_type dev. "
            "Set alice's agent_type to lead or update the planned lead."
        ),
    ]
    assert [finding.blocking for finding in findings] == [False, False]


def test_start_reports_findings_before_blocking_refusal(tmp_path, monkeypatch, capsys):
    cfg, events = config(tmp_path), []
    profile = SimpleNamespace(
        validate=lambda _ctx: [Finding("blocked-1", True)],
        start=lambda _ctx: events.append("start"),
        stop=lambda _ctx: None,
    )
    monkeypatch.setattr(cli.phase, "load", lambda *_: cfg)
    monkeypatch.setattr(cli, "_check_installed_version", lambda *args, **kwargs: None)
    monkeypatch.setattr(cli, "_record_installed_python", lambda *_: None)
    monkeypatch.setattr(cli.atm, "validate_phase", lambda *_: None)
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli, "_validate_beads", lambda *_: None)
    monkeypatch.setattr(cli, "_load_profile", lambda *_: SimpleNamespace(config=cfg, profile=profile, context=object()))
    with pytest.raises(RuntimeError, match="PLUGIN_FINDINGS"):
        cli.start("sample", cwd=tmp_path)
    assert capsys.readouterr().err == "Finding blocked-1 (blocking=true)\n"
    assert events == []


def test_start_surfaces_rollback_refusal(tmp_path, monkeypatch):
    cfg = config(tmp_path)
    profile = SimpleNamespace(validate=lambda _ctx: [], start=lambda _ctx: None, stop=lambda _ctx: None)
    monkeypatch.setattr(cli.phase, "load", lambda *_: cfg)
    monkeypatch.setattr(cli, "_check_installed_version", lambda *args, **kwargs: None)
    monkeypatch.setattr(cli, "_record_installed_python", lambda *_: None)
    monkeypatch.setattr(cli.atm, "validate_phase", lambda *_: None)
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli, "_validate_beads", lambda *_: None)
    monkeypatch.setattr(cli, "_load_profile", lambda *_: SimpleNamespace(config=cfg, profile=profile, context=object()))
    monkeypatch.setattr(
        cli.atm, "register_phase", lambda *_: Refusal(ErrorId.ATM_UNAVAILABLE, reason="register failed")
    )
    monkeypatch.setattr(cli.atm, "disable_phase", lambda *_: Refusal(ErrorId.ATM_UNAVAILABLE, reason="rollback failed"))
    with pytest.raises(RuntimeError, match="Rollback failed: ATM_UNAVAILABLE") as error:
        cli.start("sample", cwd=tmp_path)
    assert "register failed" in str(error.value)
    assert "rollback failed" in str(error.value)


def test_blocking_plugin_finding_refuses_before_start_side_effects(tmp_path, monkeypatch):
    events, cfg = [], config(tmp_path)
    profile = SimpleNamespace(
        validate=lambda _ctx: [Finding("finding-1", True)],
        start=lambda _ctx: events.append("start"),
        stop=lambda _ctx: None,
    )
    monkeypatch.setattr(cli.phase, "load", lambda *_: cfg)
    monkeypatch.setattr(cli, "_check_installed_version", lambda *args, **kwargs: None)
    monkeypatch.setattr(cli.atm, "validate_phase", lambda *_: None)
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli, "_validate_beads", lambda *_: None)
    monkeypatch.setattr(cli, "_load_profile", lambda *_: SimpleNamespace(config=cfg, profile=profile, context=object()))
    monkeypatch.setattr(cli.atm, "register_phase", lambda *_: events.append("register"))
    with pytest.raises(RuntimeError, match="PLUGIN_FINDINGS"):
        cli.start("sample", cwd=tmp_path)
    assert events == []
    assert not (tmp_path / ".atm-bd/installed.toml").exists()


def test_phase_lead_roster_miss_is_typed_warning_and_nonblocking(tmp_path, monkeypatch, capsys):
    cfg, events = config(tmp_path), []
    monkeypatch.setattr(atm, "read_team_roles", lambda *_, **__: {})
    diagnostic = atm.validate_phase_lead(cfg, tmp_path)
    assert isinstance(diagnostic, Refusal)
    assert diagnostic.id == ErrorId.PHASE_LEAD_NOT_ON_TEAM
    assert diagnostic.message(Hook.START) == (
        "PHASE_LEAD_NOT_ON_TEAM: phase-lead phase-lead is not on team test-team. "
        "Add the agent to that team or set phase-lead to a team member in "
        ".atm-bd/phase-sample.toml, then run atm-bd start --phase sample again."
    )

    profile = SimpleNamespace(
        validate=lambda _ctx: [], start=lambda _ctx: events.append("start"), stop=lambda _ctx: None
    )
    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kwargs: cfg)
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: diagnostic)
    monkeypatch.setattr(cli, "_check_installed_version", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(cli, "_record_installed_python", lambda *_args: None)
    monkeypatch.setattr(cli.atm, "validate_phase", lambda *_: None)
    monkeypatch.setattr(cli, "_validate_beads", lambda *_: None)
    monkeypatch.setattr(cli, "_load_profile", lambda *_: SimpleNamespace(config=cfg, profile=profile, context=object()))
    monkeypatch.setattr(cli.atm, "register_phase", lambda *_: None)

    cli.start("sample", cwd=tmp_path)

    assert events == ["start"]
    assert capsys.readouterr().err == f"Finding {diagnostic.message(Hook.START)} (blocking=false)\n"


def test_phase_lead_membership_does_not_require_lead_agent_type(tmp_path, monkeypatch):
    cfg = config(tmp_path)
    monkeypatch.setattr(atm, "read_team_roles", lambda *_, **__: {"phase-lead": "qa"})

    assert atm.validate_phase_lead(cfg, tmp_path) is None


def test_stop_disables_registrations_before_plugin_stop_and_is_repeatable(tmp_path, monkeypatch):
    events, cfg = [], config(tmp_path)
    profile = SimpleNamespace(stop=lambda _ctx: events.append("plugin-stop"))
    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kwargs: cfg)
    monkeypatch.setattr(cli.phase, "load_identity_for_stop", lambda *_: ("sample", "test-team"))
    monkeypatch.setattr(cli, "_load_profile", lambda *_: SimpleNamespace(config=cfg, profile=profile, context=object()))
    monkeypatch.setattr(cli.atm, "disable_phase", lambda *_: events.append("disable"))
    cli.stop("sample", cwd=tmp_path)
    cli.stop("sample", cwd=tmp_path)
    assert events == ["disable", "plugin-stop", "disable", "plugin-stop"]


def test_stop_deregisters_legacy_phase_using_only_phase_and_team(tmp_path, monkeypatch):
    phase_file = tmp_path / ".atm-bd" / "phase-sample.toml"
    phase_file.parent.mkdir()
    phase_file.write_text('phase = "sample"\nteam = "team-before-migration"\n', encoding="utf-8")
    disabled = []
    monkeypatch.setattr(cli.atm, "disable_phase", lambda team, name, cwd: disabled.append((team, name, cwd)))

    cli.stop("sample", cwd=tmp_path)

    assert disabled == [("team-before-migration", "sample", tmp_path.resolve())]


def test_stop_reports_invalid_shared_config_after_deregistering(tmp_path, monkeypatch, capsys):
    disabled = []
    refusal = Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="team must be non-empty")
    monkeypatch.setattr(cli.phase, "load_identity_for_stop", lambda *_: ("sample", "test-team"))
    monkeypatch.setattr(cli.atm, "disable_phase", lambda team, name, cwd: disabled.append((team, name, cwd)))
    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kwargs: refusal)

    cli.stop("sample", cwd=tmp_path)

    assert disabled == [("test-team", "sample", tmp_path.resolve())]
    assert capsys.readouterr().err == (
        "PHASE_CONFIG_INVALID: Invalid phase config (team must be non-empty). Fix it, then run atm-bd start again.\n"
    )


def test_phase_hooks_and_cron_exist_only_while_phase_is_active(tmp_path, monkeypatch):
    """Use the shipped lite profile, phase file and hook scripts with controlled command inputs."""
    root = Path(__file__).resolve().parents[4]
    phase_fixture = root / "plugins" / "atm-bd-lite" / "tests" / "fixtures" / "phase-lite.toml"
    monkeypatch.setattr("atm_bd.plugins.require_cache", lambda: None)
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    phase_dir = tmp_path / ".atm-bd"
    (phase_dir / "phase-lite.toml").write_text(phase_fixture.read_text(encoding="utf-8"), encoding="utf-8")
    installed_scripts = tmp_path / ".claude" / "skills" / "atm-bd-lite" / "scripts"
    assert (installed_scripts / "atm-bd-task-assign-hook.py").is_file()
    unrelated_scripts = tmp_path / ".claude" / "skills" / "unrelated" / "scripts"
    unrelated_scripts.mkdir(parents=True)
    (unrelated_scripts / "atm-bd-task-assign-hook.py").write_text("TIMEOUT_MS = 1000\n", encoding="utf-8")
    cwd_shadow = tmp_path / "atm-bd-task-assign-hook.py"
    cwd_shadow.write_text("TIMEOUT_MS = 1000\n", encoding="utf-8")
    cfg = cli.phase.load(tmp_path, "lite")
    assert isinstance(cfg, PhaseConfig)
    loaded = cli._load_profile(cfg, tmp_path)
    assert type(loaded.profile) is atm_bd_lite.PhaseProfile
    assert loaded.profile.validate(loaded.context) == []

    events = []
    other = ("other-team", "other-phase")
    rows = {
        "hook": [{"team": other[0], "phase": other[1], "hook": "task.close", "active": True}],
        "cron": [{"team": other[0], "phase": other[1], "name": "other", "active": True}],
    }

    def run(args, team, phase, cwd):
        assert args[0] == "atm" and cwd == tmp_path
        kind, operation = args[1:3]
        assert kind in rows
        assert args[args.index("--phase") + 1] == phase
        events.append(f"{kind}-{operation}")
        active = [r for r in rows[kind] if r["team"] == team and r["phase"] == phase and r["active"]]
        if operation == "list":
            return subprocess.CompletedProcess(args, 0, json.dumps(active), "")
        if operation in ("register", "start"):
            name_key = "hook" if kind == "hook" else "name"
            name = args[3]
            if any(r[name_key] == name for r in active):
                return subprocess.CompletedProcess(args, 1, "", "already active")
            row = {
                "team": team,
                "phase": phase,
                name_key: name,
                "active": True,
                "module_path": args[args.index("--module") + 1],
                "cwd": str(cwd.resolve()),
            }
            if kind == "cron":
                row["cron_expr"] = args[args.index("--cron") + 1]
                row["custom"] = json.loads(args[args.index("--custom") + 1])
            rows[kind].append(row)
            return subprocess.CompletedProcess(args, 0, "", "")
        assert (kind, operation) in (("hook", "disable"), ("cron", "end"))
        for row in active:
            row["active"] = False
        return subprocess.CompletedProcess(args, 0 if active else 1, "", "")

    def active(kind, team, phase):
        return [r for r in rows[kind] if r["team"] == team and r["phase"] == phase and r["active"]]

    def bd_run(args, **_kwargs):
        assert args == ["bd", "list", "--json"]
        return subprocess.CompletedProcess(args, 0, "[]", "")

    monkeypatch.setattr(atm, "_run", run)
    monkeypatch.setattr(cli, "run_command", bd_run)
    monkeypatch.setattr(atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(atm, "read_team_roles", lambda *_, **__: {"lead": "lead"})

    monkeypatch.setenv("ATM_IDENTITY", "lead")
    assert atm.validate_phase(cfg, tmp_path) is None
    assert not active("hook", cfg.team, cfg.phase) and not active("cron", cfg.team, cfg.phase)
    cli.start("lite", cwd=tmp_path)
    hook_rows = active("hook", cfg.team, cfg.phase)
    assert [r["hook"] for r in hook_rows] == ["task.assign", "task.start", "task.close"]
    assert all(Path(r["module_path"]).parent == installed_scripts.resolve() for r in hook_rows)
    cron_rows = active("cron", cfg.team, cfg.phase)
    assert [r["name"] for r in cron_rows] == ["lite"]
    assert all(Path(r["module_path"]).parent == installed_scripts.resolve() for r in cron_rows)
    cli.start("lite", cwd=tmp_path)  # duplicate registration exercises list and idempotence
    assert len(active("hook", cfg.team, cfg.phase)) == 3
    assert len(active("cron", cfg.team, cfg.phase)) == 1
    cli.stop("lite", cwd=tmp_path)
    assert not active("hook", cfg.team, cfg.phase) and not active("cron", cfg.team, cfg.phase)
    cli.stop("lite", cwd=tmp_path)  # already inactive exercises list and idempotence
    assert len(active("hook", *other)) == len(active("cron", *other)) == 1
    assert events.index("hook-register") < events.index("cron-start")
    assert events.index("hook-disable") < events.index("cron-end")
    assert "hook-list" in events and "cron-list" in events


@pytest.mark.parametrize("case", ["missing", "ambiguous"])
def test_phase_module_resolution_refuses_missing_or_ambiguous_profile_scripts(tmp_path, case, monkeypatch):
    root = Path(__file__).resolve().parents[4]
    fixture = root / "plugins" / "atm-bd-lite" / "tests" / "fixtures" / "phase-lite.toml"
    monkeypatch.setattr("atm_bd.plugins.require_cache", lambda: None)
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    phase_path = tmp_path / ".atm-bd" / "phase-lite.toml"
    phase_path.write_text(fixture.read_text(encoding="utf-8"), encoding="utf-8")
    scripts = tmp_path / ".claude" / "skills" / "atm-bd-lite" / "scripts"
    if case == "missing":
        (scripts / "atm-bd-task-assign-hook.py").unlink()
        unrelated = tmp_path / ".claude" / "skills" / "unrelated" / "scripts"
        unrelated.mkdir(parents=True)
        (unrelated / "atm-bd-task-assign-hook.py").write_text("TIMEOUT_MS = 2500\n", encoding="utf-8")
    else:
        text = phase_path.read_text(encoding="utf-8").replace(
            'module = "atm-bd-task-assign-hook"', 'module = "ambiguous"', 1
        )
        phase_path.write_text(text, encoding="utf-8")
        (scripts / "ambiguous.py").write_text("TIMEOUT_MS = 2500\n", encoding="utf-8")
        (scripts / "ambiguous").mkdir()
        (scripts / "ambiguous" / "__init__.py").write_text("TIMEOUT_MS = 2500\n", encoding="utf-8")

    cfg = cli.phase.load(tmp_path, "lite")
    assert isinstance(cfg, PhaseConfig)
    refusal = atm.validate_phase(cfg, tmp_path)
    assert isinstance(refusal, Refusal)
    assert refusal is not None
    assert refusal.id == ErrorId.PHASE_CONFIG_INVALID


def test_single_component_importable_module_resolves_from_repo_venv(tmp_path, monkeypatch):
    site_packages = tmp_path / ".venv" / "lib" / "python3.11" / "site-packages"
    site_packages.mkdir(parents=True)
    installed_module = site_packages / "mypkg.py"
    installed_module.write_text("VALUE = 1\n", encoding="utf-8")
    monkeypatch.setattr(sys, "path", ["", str(tmp_path), str(site_packages)])

    assert atm._module_path("mypkg", tmp_path, "atm_bd_lite") == installed_module.resolve()


def test_single_component_cwd_module_is_not_an_import_fallback(tmp_path, monkeypatch):
    cwd_module = tmp_path / "mypkg.py"
    cwd_module.write_text("VALUE = 1\n", encoding="utf-8")
    monkeypatch.setattr(sys, "path", ["", str(tmp_path)])

    with pytest.raises(ModuleNotFoundError):
        atm._module_path("mypkg", tmp_path, "atm_bd_lite")


def test_phase_loader_rejects_empty_team_and_unsafe_phase(tmp_path, monkeypatch):
    cfg = config(tmp_path)
    monkeypatch.setattr(phase, "load_phase_config", lambda _path, **_kwargs: cfg)
    assert isinstance(phase.load(tmp_path, "../unsafe"), Refusal)
    cfg.team = ""
    assert isinstance(phase.load(tmp_path, "sample"), Refusal)


def test_phase_profile_context_resolves_main_repo_from_beads_repo(tmp_path, monkeypatch):
    cfg = config(tmp_path, external_repo="../main")
    plugin = SimpleNamespace(
        PhaseProfile=type(
            "PhaseProfile",
            (),
            {"validate": lambda _self, _ctx: [], "start": lambda _self, _ctx: None, "stop": lambda _self, _ctx: None},
        )
    )
    monkeypatch.setattr("importlib.import_module", lambda _name: plugin)
    loaded = cli._load_profile(cfg, tmp_path)
    assert loaded.context.config is cfg and loaded.context.plugin == {"flag": True}
    assert loaded.context.team == "test-team" and loaded.context.beads_repo == tmp_path
    assert loaded.context.main_repo == (tmp_path / "../main").resolve()


def test_cli_requires_phase_and_forwards_start_override():
    with pytest.raises(SystemExit):
        cli.main(["start"])
    calls, original = [], cli.start
    cli.start = lambda phase_name, *, override=False: calls.append((phase_name, override))  # type: ignore[assignment]
    try:
        assert cli.main(["start", "--phase", "sample", "--override"]) == 0
    finally:
        cli.start = original  # type: ignore[assignment]
    assert calls == [("sample", True)]


def test_phase_file_template_is_accepted_by_shared_parser():
    root = Path(__file__).resolve().parents[4]
    loaded = load_phase_config(str(root / "docs/atm-bd/phase-template.toml"))
    assert isinstance(loaded, PhaseConfig)
    assert loaded.plugin.profile.package == "example_plugin"
    assert loaded.phase_lead == "example-lead"
    assert loaded.hooks[0].timeout_ms == 2500


def test_team_role_read_maps_assignee_names_to_agent_types_once_and_is_bounded(tmp_path):
    calls = []

    def runner(args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(
            args,
            0,
            json.dumps(
                {"team": "test-team", "members": [{"name": "ab-quality", "alias": "quality", "agent_type": "qa"}]}
            ),
            "",
        )

    roles = atm.read_team_roles("test-team", "sample", tmp_path, runner)

    assert roles == {"ab-quality": "qa", "quality": "qa"}
    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args == ["atm", "members", "--team", "test-team", "--json"]
    assert kwargs["timeout"] == COMMAND_TIMEOUT_SECONDS
    assert kwargs["env"]["ATM_TEAM"] == "test-team"


def test_team_role_read_failure_is_atm_unavailable(tmp_path):
    def runner(args, **kwargs):
        raise subprocess.TimeoutExpired(args, kwargs["timeout"])

    refusal = atm.read_team_roles("test-team", "sample", tmp_path, runner)

    assert isinstance(refusal, Refusal)
    assert cast(Refusal, refusal).id == ErrorId.ATM_UNAVAILABLE


@pytest.mark.parametrize("caller", ["other", "", "phase-lead@wrong-team"])
def test_start_refuses_non_lead_before_side_effects(tmp_path, monkeypatch, caller):
    monkeypatch.setenv("ATM_IDENTITY", caller)
    monkeypatch.setattr(cli.phase, "load", lambda *_: config(tmp_path))
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: pytest.fail("started validation"))
    with pytest.raises(cli.CommandFailure) as caught:
        cli.start("sample", cwd=tmp_path)
    assert "REQUEST_INVALID" in str(caught.value)
    assert "Run atm-bd start as phase-lead" in str(caught.value)


def test_start_accepts_qualified_lead(tmp_path, monkeypatch):
    monkeypatch.setenv("ATM_IDENTITY", "phase-lead@test-team")
    monkeypatch.setattr(cli.phase, "load", lambda *_: config(tmp_path))
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: Refusal(ErrorId.ATM_UNAVAILABLE, reason="stop"))
    with pytest.raises(cli.CommandFailure, match="ATM_UNAVAILABLE"):
        cli.start("sample", cwd=tmp_path)
