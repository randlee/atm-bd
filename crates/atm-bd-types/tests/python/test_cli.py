"""Deterministic tests for phase start/stop ordering and ATM caller context."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import atm, cli
from atm_bd_types import ErrorId, Finding, Hook, PhaseConfig, load_phase_config


def config(tmp_path: Path, *, external_repo: str | None = None):
    return SimpleNamespace(
        phase="sample",
        team="test-team",
        external_repo=external_repo,
        hooks=[SimpleNamespace(name=Hook.TASK_ASSIGN, module="plugin.assign", timeout_ms=2500)],
        cron=[
            SimpleNamespace(name="sample", expression="0 * * * * *", module="plugin.cron", stop="atm cron stop sample")
        ],
        plugin=SimpleNamespace(
            profile=SimpleNamespace(package="plugin", class_name="PhaseProfile"), settings={"flag": True}
        ),
    )


def test_atm_operations_use_team_scope_and_caller_identity_without_as(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(atm, "_module_path", lambda _module: tmp_path / "module.py")
    monkeypatch.setattr(
        atm, "_run", lambda args, team, cwd: calls.append((args, team, cwd)) or SimpleNamespace(stdout="[]")
    )
    monkeypatch.setenv("ATM_IDENTITY", "caller")

    atm.register_hook("test-team", "sample", "task.assign", "plugin.assign", 2500, tmp_path)
    atm.start_cron("test-team", "sample", "sample", "0 * * * * *", "plugin.cron", "atm cron stop sample", tmp_path)
    atm.disable_phase("test-team", "sample", tmp_path)
    atm.send_report("test-team", "caller", "finding", tmp_path)

    assert [call[1:] for call in calls] == [("test-team", tmp_path)] * 5
    assert calls[0][0][:4] == ["atm", "hook", "register", "task.assign"]
    assert str(tmp_path / "module.py") in calls[0][0]
    assert calls[1][0][:4] == ["atm", "cron", "start", "sample"]
    assert '{"stop":"atm cron stop sample"}' in calls[1][0]
    assert calls[2][0] == ["atm", "hook", "disable", "--phase", "sample"]
    assert calls[3][0] == ["atm", "cron", "end", "--phase", "sample"]
    assert calls[4][0] == ["atm", "send", "--team", "test-team", "caller", "finding"]
    assert all("--as" not in call[0] for call in calls)


def test_atm_subprocess_sets_team_without_replacing_identity(tmp_path, monkeypatch):
    observed = {}

    def run(args, **kwargs):
        observed.update(args=args, **kwargs)
        return SimpleNamespace(stdout="", stderr="", returncode=0)

    monkeypatch.setenv("ATM_IDENTITY", "caller")
    monkeypatch.setattr("subprocess.run", run)
    atm._run(["atm", "hook", "list"], "test-team", tmp_path)

    assert observed["env"]["ATM_IDENTITY"] == "caller"
    assert observed["env"]["ATM_TEAM"] == "test-team"
    assert "--as" not in observed["args"]


def test_registration_error_is_idempotent_only_when_existing_row_matches(tmp_path, monkeypatch):
    monkeypatch.setattr(atm, "_module_path", lambda _module: tmp_path / "module.py")
    monkeypatch.setattr(
        atm,
        "_run",
        lambda args, *_: (
            (_ for _ in ()).throw(subprocess.CalledProcessError(1, args))
            if args[1:3] == ["hook", "register"]
            else SimpleNamespace(
                stdout=json.dumps(
                    [
                        {
                            "team": "test-team",
                            "phase": "sample",
                            "hook": "task.assign",
                            "active": True,
                            "module_path": str(tmp_path / "module.py"),
                            "cwd": str(tmp_path),
                            "timeout_ms": 2500,
                        }
                    ]
                )
            )
        ),
    )
    atm.register_hook("test-team", "sample", "task.assign", "plugin.assign", 2500, tmp_path)


def test_cron_start_error_is_idempotent_when_existing_row_matches(tmp_path, monkeypatch):
    monkeypatch.setattr(atm, "_module_path", lambda _module: tmp_path / "module.py")

    def run(args, *_):
        if args[1:3] == ["cron", "start"]:
            raise subprocess.CalledProcessError(1, args)
        return SimpleNamespace(
            stdout=json.dumps(
                [
                    {
                        "team": "test-team",
                        "phase": "sample",
                        "name": "sample",
                        "active": True,
                        "module_path": str(tmp_path / "module.py"),
                        "cwd": str(tmp_path),
                        "cron_expr": "0 * * * * *",
                        "custom": {"stop": "atm cron stop sample"},
                    }
                ]
            )
        )

    monkeypatch.setattr(atm, "_run", run)
    atm.start_cron("test-team", "sample", "sample", "0 * * * * *", "plugin.cron", "atm cron stop sample", tmp_path)


def test_installed_record_version_gate_and_override(tmp_path, monkeypatch):
    installed = tmp_path / ".atm-bd" / "installed.toml"
    installed.parent.mkdir()
    installed.write_text('["atm-bd"]\nversion = "0.21.0"\n', encoding="utf-8")
    monkeypatch.setattr("atm_bd.__version__", "0.22.0")

    with pytest.raises(RuntimeError, match=ErrorId.ATM_BD_VERSION_MISMATCH.name) as error:
        cli._check_installed_version(tmp_path, override=False)
    assert "atm-bd upgrade" in str(error.value) and "--override" in str(error.value)
    cli._check_installed_version(tmp_path, override=True)
    installed.write_text('["atm-bd"]\nversion = "0.22.0"\n', encoding="utf-8")
    cli._check_installed_version(tmp_path, override=False)


def test_start_performs_checks_and_plugin_validation_before_changes(tmp_path, monkeypatch):
    events = []
    cfg = config(tmp_path)
    profile = SimpleNamespace(
        validate=lambda ctx: events.append(("validate", ctx)) or [],
        start=lambda ctx: events.append(("plugin-start", ctx)),
        stop=lambda ctx: events.append(("plugin-stop", ctx)),
    )
    monkeypatch.setattr(cli, "_phase_config", lambda *_: (cfg, tmp_path / "phase-sample.toml"))
    monkeypatch.setattr(cli, "_check_installed_version", lambda *args, **kwargs: events.append("version"))
    monkeypatch.setattr(cli.atm, "validate_phase", lambda *_: events.append("phase"))
    monkeypatch.setattr(cli, "_validate_beads", lambda *args: events.append("beads"))
    monkeypatch.setattr(cli, "_load_profile", lambda *_: SimpleNamespace(config=cfg, profile=profile, context=object()))
    monkeypatch.setattr(cli.atm, "register_phase", lambda *args: events.append("register"))

    cli.start("sample", cwd=tmp_path)

    assert [event if isinstance(event, str) else event[0] for event in events] == [
        "version",
        "phase",
        "beads",
        "validate",
        "plugin-start",
        "register",
    ]


def test_blocking_plugin_finding_is_reported_before_start_side_effects(tmp_path, monkeypatch):
    events = []
    cfg = config(tmp_path)
    profile = SimpleNamespace(
        validate=lambda _ctx: [Finding("finding-1", True)],
        start=lambda _ctx: events.append("plugin-start"),
        stop=lambda _ctx: events.append("plugin-stop"),
    )
    monkeypatch.setattr(cli, "_phase_config", lambda *_: (cfg, tmp_path / "phase-sample.toml"))
    monkeypatch.setattr(cli, "_check_installed_version", lambda *args, **kwargs: None)
    monkeypatch.setattr(cli.atm, "validate_phase", lambda *_: None)
    monkeypatch.setattr(cli, "_validate_beads", lambda *args: None)
    monkeypatch.setattr(cli, "_load_profile", lambda *_: SimpleNamespace(config=cfg, profile=profile, context=object()))
    monkeypatch.setenv("ATM_IDENTITY", "caller")
    monkeypatch.setattr(cli.atm, "send_report", lambda *args: events.append(args))
    monkeypatch.setattr(cli.atm, "register_phase", lambda *args: events.append("register"))

    with pytest.raises(RuntimeError, match="PLUGIN_FINDINGS"):
        cli.start("sample", cwd=tmp_path)

    assert events == [("test-team", "caller", "atm-bd start finding: finding-1 (blocking=true)", tmp_path)]


def test_stop_disables_registrations_before_plugin_stop(tmp_path, monkeypatch):
    events = []
    cfg = config(tmp_path)
    profile = SimpleNamespace(stop=lambda _ctx: events.append("plugin-stop"))
    monkeypatch.setattr(cli, "_phase_config", lambda *_: (cfg, tmp_path / "phase-sample.toml"))
    monkeypatch.setattr(cli, "_load_profile", lambda *_: SimpleNamespace(config=cfg, profile=profile, context=object()))
    monkeypatch.setattr(cli.atm, "disable_phase", lambda *_: events.append("disable"))

    cli.stop("sample", cwd=tmp_path)

    assert events == ["disable", "plugin-stop"]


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
    assert loaded.context.config is cfg
    assert loaded.context.plugin == {"flag": True}
    assert loaded.context.team == "test-team"
    assert loaded.context.beads_repo == tmp_path
    assert loaded.context.main_repo == (tmp_path / "../main").resolve()


def test_cli_requires_phase_and_supports_start_override():
    parser_calls = []
    original = cli.start
    cli.start = lambda phase_name, *, override=False: parser_calls.append((phase_name, override))  # type: ignore[assignment]
    try:
        assert cli.main(["start", "--phase", "sample", "--override"]) == 0
    finally:
        cli.start = original  # type: ignore[assignment]
    assert parser_calls == [("sample", True)]


def test_phase_file_template_is_accepted_by_shared_parser():
    root = Path(__file__).resolve().parents[4]
    loaded = load_phase_config(str(root / "docs/atm-bd/phase-template.toml"))
    assert isinstance(loaded, PhaseConfig)
    assert loaded.plugin.profile.package == "example_plugin"
    assert loaded.hooks[0].timeout_ms == 2500
