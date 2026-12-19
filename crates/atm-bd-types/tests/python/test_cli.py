"""Deterministic tests for phase start/stop ordering and ATM caller context."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import atm_bd
import atm_bd_lite
import pytest
from atm_bd import COMMAND_TIMEOUT_SECONDS, START_STOP_COMMAND_TIMEOUT_SECONDS, atm, cli, command, phase, profile
from atm_bd.bd import Bd
from atm_bd.cron_errors import CommandFailure
from atm_bd.profile import CoreProfile
from atm_bd_types import ErrorId, Finding, Hook, PhaseConfig, Queues, Refusal, TaskFact, TaskState, load_phase_config
from conftest import install_sc_gh_stack


@pytest.fixture(autouse=True)
def start_caller(monkeypatch):
    monkeypatch.setenv("ATM_IDENTITY", "phase-lead")
    monkeypatch.setattr(Bd, "ready", lambda *_args, **_kwargs: [])


def config(tmp_path: Path, *, external_repo: str | None = None):
    return SimpleNamespace(
        phase="sample",
        team="test-team",
        phase_lead="phase-lead",
        external_repo=external_repo,
        plugin=SimpleNamespace(profile="stub", settings={"flag": True}),
    )


class StubProfile(CoreProfile):
    """Records the phase each method is called with; `fail` names the command that atm refuses."""

    def __init__(self, events=None, findings=()):
        self.events, self.findings = [] if events is None else events, list(findings)

    def _note(self, method, ctx):
        self.events.append((method, ctx.config.phase if ctx.config else None))

    def install(self, ctx):
        return self._note("install", ctx) or []

    def start(self, ctx):
        return self._note("start", ctx) or [["atm", "stub", "start"]]

    def stop(self, ctx):
        return self._note("stop", ctx) or [["atm", "stub", "stop"]]

    def validate(self, ctx):
        return self._note("validate", ctx) or self.findings

    def cron(self, ctx):
        return self._note("cron", ctx) or [["atm", "send", "dev", "work"]]

    def queues(self, ctx):
        return self._note("queues", ctx) or Queues(["a"], ["b"], ["c"], ["d"], self.cron(ctx))

    def console(self, ctx):
        return self._note("console", ctx) or 7

    def session_context(self, ctx, role):
        return self._note("session_context", ctx) or [f"{role} line"]


def wire(monkeypatch, tmp_path, profile, *, refuse=()):
    """Run cli commands against `profile` with every atm command observed instead of run."""
    cfg, sent = config(tmp_path), []
    phase_dir = tmp_path / ".atm-bd"
    phase_dir.mkdir(exist_ok=True)
    (phase_dir / "phase-sample.toml").write_text('phase = "sample"\nteam = "test-team"\n')
    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kwargs: cfg)
    monkeypatch.setattr(cli.phase, "load_identity_for_stop", lambda *_: ("sample", "test-team"))
    monkeypatch.setattr(cli.plugins, "resolve", lambda _name, _repo: profile)
    monkeypatch.setattr(cli.plugins, "profile_root", lambda _name: tmp_path / "profile-assets")
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli.atm, "_members", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(cli, "_idle_agents", lambda _loaded: [])
    monkeypatch.setattr(cli, "assign_actions", lambda *_args, **_kwargs: ([], []))

    def run(args, *_):
        sent.append(args)
        if args[-1] in refuse:
            return Refusal(ErrorId.ATM_UNAVAILABLE, reason=f"{args[-1]} failed")
        return subprocess.CompletedProcess(args, 0, "[]", "")

    monkeypatch.setattr(atm, "_run", run)
    return sent


DISABLE = atm.stop_commands("sample")


def successful(*_args, **_kwargs):
    return subprocess.CompletedProcess([], 0, "[]", "")


def test_atm_operations_use_team_scope_and_no_identity_messages(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(
        atm, "_run", lambda args, team, phase, cwd: calls.append((args, team, phase, cwd)) or successful()
    )
    commands = [
        atm.hook_command("task.assign", tmp_path / "module.py", "sample", tmp_path),
        atm.cron_command("sample", "0 * * * * *", tmp_path / "module.py", "sample", tmp_path),
        *atm.stop_commands("sample"),
    ]
    assert atm.run_commands(commands, "test-team", "sample", tmp_path) is None
    assert len(calls) == 4
    assert calls[0][0][:4] == ["atm", "hook", "register", "task.assign"]
    assert str(tmp_path / "module.py") in calls[0][0]
    assert calls[1][0][:4] == ["atm", "cron", "start", "sample"]
    assert "--until-hook" in calls[1][0]
    assert calls[2][0] == ["atm", "hook", "disable", "--phase", "sample"]
    assert calls[3][0] == ["atm", "cron", "end", "--phase", "sample"]
    assert all(call[1:3] == ("test-team", "sample") for call in calls)


@pytest.mark.parametrize("kind", ["hook", "cron"])
def test_registration_error_is_idempotent_when_existing_row_matches(tmp_path, monkeypatch, kind):
    module = tmp_path / "module.py"
    row = {"team": "test-team", "phase": "sample", "active": True, "module_path": str(module)}
    row.update({"cwd": str(tmp_path.resolve()), "hook": "task.assign", "name": "sample", "cron_expr": "0 * * * * *"})
    command = (
        atm.hook_command("task.assign", module, "sample", tmp_path)
        if kind == "hook"
        else atm.cron_command("sample", "0 * * * * *", module, "sample", tmp_path)
    )

    def run(args, *_):
        if args[2] == "list":
            return subprocess.CompletedProcess(args, 0, json.dumps([row]), "")
        return subprocess.CompletedProcess(args, 1, "", "already registered")

    monkeypatch.setattr(atm, "_run", run)
    assert atm.run_commands([command], "test-team", "sample", tmp_path) is None
    row["module_path"] = str(tmp_path / "other.py")
    refusal = atm.run_commands([command], "test-team", "sample", tmp_path)
    assert isinstance(refusal, Refusal) and refusal.id == ErrorId.ATM_UNAVAILABLE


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
    assert COMMAND_TIMEOUT_SECONDS == 5.0


def test_start_warns_about_older_skill_and_requires_override(tmp_path, monkeypatch, capsys):
    profile = StubProfile()
    wire(monkeypatch, tmp_path, profile)
    monkeypatch.setattr(cli.venvs, "skill_version", lambda *_: "1.0")
    monkeypatch.setattr(cli.venvs, "distribution", lambda *_: SimpleNamespace(version="2.0"))
    monkeypatch.setattr(cli.venvs, "floor_warning", lambda *_: "PROFILE_FLOOR_UNMET")
    with pytest.raises(CommandFailure, match="PROFILE_VERSION_OLDER.*--override"):
        cli.start("sample", cwd=tmp_path)
    assert "PROFILE_FLOOR_UNMET" in capsys.readouterr().err
    cli.start("sample", cwd=tmp_path, override=True)
    assert "PROFILE_VERSION_OLDER" in capsys.readouterr().err


def test_start_refuses_unversioned_skill(tmp_path, monkeypatch):
    profile = StubProfile()
    sent = wire(monkeypatch, tmp_path, profile)
    skill = tmp_path / ".claude/skills/stub/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nname: stub\n---\n")
    with pytest.raises(CommandFailure, match="PROFILE_VERSION_INVALID: .* has no version"):
        cli.start("sample", cwd=tmp_path)
    assert profile.events == [] and sent == []


def test_start_performs_checks_and_plugin_validation_before_changes(tmp_path, monkeypatch):
    profile = StubProfile()
    sent = wire(monkeypatch, tmp_path, profile)
    cli.start("sample", cwd=tmp_path)
    cli.start("sample", cwd=tmp_path)
    once = [("validate", "sample"), ("start", "sample")]
    assert profile.events == once * 2
    assert sent == [["atm", "stub", "start"]] * 2


def test_failed_registration_restores_installed_record_bytes(tmp_path, monkeypatch):
    path = tmp_path / ".atm-bd" / "installed.toml"
    path.parent.mkdir()
    original = b'[atm-bd]\nversion = "0.23.0"\n'
    path.write_bytes(original)
    profile = StubProfile()
    sent = wire(monkeypatch, tmp_path, profile, refuse=("start",))

    with pytest.raises(RuntimeError, match=ErrorId.ATM_UNAVAILABLE.name):
        cli.start("sample", cwd=tmp_path)

    assert sent == [["atm", "stub", "start"], *DISABLE, ["atm", "stub", "stop"]]
    assert path.read_bytes() == original
    assert not (path.parent / "python").exists()


def test_nonblocking_findings_are_printed_and_do_not_block_start(tmp_path, monkeypatch, capsys):
    profile = StubProfile(findings=[Finding("info", False)])
    sent = wire(monkeypatch, tmp_path, profile)
    cli.start("sample", cwd=tmp_path)
    assert sent == [["atm", "stub", "start"]]
    assert (
        capsys.readouterr().err
        == "PLUGIN_FINDINGS: finding=info, blocking=false. Resolve the plug-in findings, then retry atm-bd start. You are the phase-lead: fix the errors immediately.\n"
    )


@pytest.mark.parametrize("command", [cli.start, cli.verify])
def test_blocking_finding_is_reported_and_refuses_before_side_effects(tmp_path, monkeypatch, capsys, command):
    profile = StubProfile(findings=[Finding("blocked-1", True)])
    sent = wire(monkeypatch, tmp_path, profile)
    with pytest.raises(RuntimeError, match="PLUGIN_FINDINGS"):
        command("sample", cwd=tmp_path)
    assert (
        capsys.readouterr().err
        == f"PLUGIN_FINDINGS: finding=blocked-1, blocking=true. Resolve the plug-in findings, then retry atm-bd {command.__name__}. You are the phase-lead: fix the errors immediately.\n"
    )
    assert sent == [] and ("start", "sample") not in profile.events
    assert not (tmp_path / ".atm-bd/installed.toml").exists()


def test_start_surfaces_rollback_refusal(tmp_path, monkeypatch):
    wire(monkeypatch, tmp_path, StubProfile(), refuse=("start", "stop"))
    with pytest.raises(RuntimeError, match="Rollback failed: ATM_UNAVAILABLE") as error:
        cli.start("sample", cwd=tmp_path)
    assert "start failed" in str(error.value)
    assert "stop failed" in str(error.value)


def test_phase_lead_roster_miss_is_typed_warning_and_nonblocking(tmp_path, monkeypatch, capsys):
    cfg = config(tmp_path)
    monkeypatch.setattr(atm, "read_team_roles", lambda *_: {})
    diagnostic = atm.validate_phase_lead(cfg, tmp_path)
    assert isinstance(diagnostic, Refusal)
    assert diagnostic.id == ErrorId.PHASE_LEAD_NOT_ON_TEAM
    assert diagnostic.message(Hook.START) == (
        "PHASE_LEAD_NOT_ON_TEAM: phase-lead phase-lead is not on team test-team. "
        "Add the agent to that team or set phase-lead to a team member in "
        ".atm-bd/phase-sample.toml, then run atm-bd start --phase sample again."
    )

    sent = wire(monkeypatch, tmp_path, StubProfile())
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: diagnostic)

    cli.start("sample", cwd=tmp_path)

    assert sent == [["atm", "stub", "start"]]
    assert (
        capsys.readouterr().err
        == f"{diagnostic.message(Hook.START)} You are the phase-lead: fix the errors immediately.\n"
    )


def test_phase_lead_membership_does_not_require_lead_agent_type(tmp_path, monkeypatch):
    cfg = config(tmp_path)
    monkeypatch.setattr(atm, "read_team_roles", lambda *_: {"phase-lead": "qa"})

    assert atm.validate_phase_lead(cfg, tmp_path) is None


def test_stop_runs_the_profiles_stop_commands_and_is_repeatable(tmp_path, monkeypatch):
    profile = StubProfile()
    sent = wire(monkeypatch, tmp_path, profile)
    cli.stop("sample", cwd=tmp_path)
    cli.stop("sample", cwd=tmp_path)
    assert profile.events == [("stop", "sample")] * 2
    assert sent == [*DISABLE, ["atm", "stub", "stop"]] * 2


def test_stop_disables_the_phase_before_it_loads_the_profile(tmp_path, monkeypatch):
    sent = wire(monkeypatch, tmp_path, StubProfile())
    monkeypatch.undo()
    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kwargs: config(tmp_path))
    monkeypatch.setattr(cli.phase, "load_identity_for_stop", lambda *_: ("sample", "test-team"))
    monkeypatch.setattr(atm, "_run", lambda args, *_: sent.append(args) or successful())
    with pytest.raises(CommandFailure, match="`atm-bd install stub`"):
        cli.stop("sample", cwd=tmp_path)
    assert sent == DISABLE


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
    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda _repo: "test")
    """Use the shipped lite profile, phase file and hook scripts with controlled command inputs."""
    root = Path(__file__).resolve().parents[4]
    phase_fixture = root / "plugins" / "atm-bd-lite" / "tests" / "fixtures" / "phase-lite.toml"
    monkeypatch.setattr("atm_bd.session_start.install.install", lambda *_args, **_kwargs: None)
    install_sc_gh_stack(tmp_path)
    (tmp_path / ".claude/project").mkdir(parents=True)
    (tmp_path / ".claude/project/quality-policy.md").write_text("# Repository Quality Policy\n")
    assert cli.main(["install", "atm-bd-lite", "--repo", str(tmp_path)]) == 0
    phase_dir = tmp_path / ".atm-bd"
    (phase_dir / "phase-lite.toml").write_text(phase_fixture.read_text(encoding="utf-8"), encoding="utf-8")
    installed_scripts = tmp_path / ".claude" / "skills" / "atm-bd-lite" / "scripts"
    assert not (installed_scripts / "atm-bd-task-assign-hook.py").exists()
    assert (tmp_path / ".claude/skills/atm-bd-lite/profile.toml").is_file()
    unrelated_scripts = tmp_path / ".claude" / "skills" / "unrelated" / "scripts"
    unrelated_scripts.mkdir(parents=True)
    (unrelated_scripts / "atm-bd-task-assign-hook.py").write_text("TIMEOUT_MS = 1000\n", encoding="utf-8")
    cwd_shadow = tmp_path / "atm-bd-task-assign-hook.py"
    cwd_shadow.write_text("TIMEOUT_MS = 1000\n", encoding="utf-8")
    cfg = cli.phase.load(tmp_path, "lite")
    assert isinstance(cfg, PhaseConfig)
    loaded = profile._load_profile(cfg, tmp_path)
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
            rows[kind].append(row)
            return subprocess.CompletedProcess(args, 0, "", "")
        assert (kind, operation) in (("hook", "disable"), ("cron", "end"))
        for row in active:
            row["active"] = False
        return subprocess.CompletedProcess(args, 0 if active else 1, "", "")

    def active(kind, team, phase):
        return [r for r in rows[kind] if r["team"] == team and r["phase"] == phase and r["active"]]

    def bd_run(args, **_kwargs):
        assert args == [
            "bd",
            "--readonly",
            "list",
            "-l",
            f"phase-{cfg.phase}",
            "--exclude-label",
            "anchor",
            "--all",
            "-n",
            "0",
            "--json",
        ]
        return subprocess.CompletedProcess(args, 0, "[]", "")

    monkeypatch.setattr(atm, "_run", run)
    monkeypatch.setattr(Bd, "run", lambda self, args, **kwargs: json.loads(bd_run(["bd", *args]).stdout))
    monkeypatch.setattr(atm, "validate_phase_lead", lambda *_: None)

    monkeypatch.setenv("ATM_IDENTITY", "lead")
    assert not active("hook", cfg.team, cfg.phase) and not active("cron", cfg.team, cfg.phase)
    cli.start("lite", cwd=tmp_path)
    hook_rows = active("hook", cfg.team, cfg.phase)
    assert [r["hook"] for r in hook_rows] == ["task.close", "task.assign", "task.start"]
    route_hook = profile.launcher()
    assert all(Path(r["module_path"]).resolve() == route_hook for r in hook_rows)
    cron_rows = active("cron", cfg.team, cfg.phase)
    assert [r["name"] for r in cron_rows] == ["lite"]
    assert all(Path(r["module_path"]).resolve() == route_hook for r in cron_rows)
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

    # Restart the scratch phase, then remove its pinned environment.
    import runpy
    import shutil
    import sys

    from atm_bd.venvs import skill_version

    monkeypatch.chdir(tmp_path)

    subprocess.run(["git", "init", "-q"], check=True)  # phase commands run in a checkout
    assert cli.main(["stop", "--phase", "lite"]) == 0
    assert cli.main(["start", "--phase", "lite"]) == 0
    version = skill_version(tmp_path, "atm-bd-lite")
    pinned = Path.home() / ".local/share/atm-bd/venvs" / f"atm-bd-{version}"
    (pinned / "bin").mkdir(parents=True)
    (pinned / "bin/python").touch()
    entry = pinned / "lib/python3.11/site-packages/atm_bd.dist-info/entry_points.txt"
    entry.parent.mkdir(parents=True)
    entry.write_text("[atm_bd.plugins]\natm-bd-lite = atm_bd_lite:PhaseProfile\n")
    helper = tmp_path / ".claude/skills/atm-beads/scripts/profile-python.py"
    assert runpy.run_path(str(helper))["selected"](tmp_path, "atm-bd-lite") == pinned / "bin/python"
    shutil.rmtree(pinned)
    result = subprocess.run(
        [sys.executable, str(route_hook), "task.assign"],
        input=json.dumps({"hook": "task.assign", "phase": "lite"}),
        capture_output=True,
        text=True,
        cwd=tmp_path,
        check=False,
    )
    assert result.returncode == 0
    assert "atm-bd install" in json.loads(result.stdout)["message"]


def test_phase_loader_rejects_empty_team_and_unsafe_phase(tmp_path, monkeypatch):
    cfg = config(tmp_path)
    monkeypatch.setattr(phase, "load_phase_config", lambda _path, **_kwargs: cfg)
    assert isinstance(phase.load(tmp_path, "../unsafe"), Refusal)
    cfg.team = ""
    assert isinstance(phase.load(tmp_path, "sample"), Refusal)


def test_phase_profile_context_resolves_main_repo_from_beads_repo(tmp_path, monkeypatch):
    cfg = config(tmp_path, external_repo="../main")
    monkeypatch.setattr(cli.plugins, "resolve", lambda _name, _repo: StubProfile())
    loaded = profile._load_profile(cfg, tmp_path, ["--extra"])
    assert loaded.context.config is cfg and loaded.context.plugin == {"flag": True}
    assert loaded.context.profile == "stub" and loaded.context.argv == ["--extra"]
    assert loaded.context.team == "test-team" and loaded.context.beads_repo == tmp_path
    assert loaded.context.main_repo == (tmp_path / "../main").resolve()


def test_each_command_calls_its_method_on_the_phases_profile(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("atm_bd.repo_config._prefix", lambda _repo: "test")
    profile = StubProfile()
    sent = wire(monkeypatch, tmp_path, profile)
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)  # phase commands run in a checkout
    (tmp_path / "profile.toml").write_text('version = "1.0"\n')
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"stub": tmp_path})
    monkeypatch.setattr(cli.plugins, "record_install", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(cli, "_write_install_report", lambda *_args: None)
    monkeypatch.setattr(cli.instructions, "_active_phases", lambda *_: [config(tmp_path)])
    monkeypatch.setattr(cli.instructions.atm, "read_team_roles", lambda *_args, **_kwargs: {"alice": "dev"})
    monkeypatch.setenv("ATM_TEAM", "test-team")
    expected = {
        "install": (["install", "stub", "--repo", str(tmp_path)], ("install", None), 0),
        "start": (["start", "--phase", "sample"], ("start", "sample"), 0),
        "verify": (["verify", "--phase", "sample"], ("validate", "sample"), 0),
        "console": (["console", "--phase", "sample"], ("console", "sample"), 7),
        "cron": (["cron", "--phase", "sample"], ("cron", "sample"), 0),
        "stop": (["stop", "--phase", "sample"], ("stop", "sample"), 0),
    }
    expected["instructions"] = (
        ["instructions", "--harness", "claude", "--identity", "alice"],
        ("session_context", "sample"),
        0,
    )
    for argv, event, status in expected.values():
        profile.events.clear()
        assert cli.main(argv) == status, capsys.readouterr().err
        assert event in profile.events
    assert sent == [["atm", "stub", "start"], ["atm", "send", "dev", "work"], *DISABLE, ["atm", "stub", "stop"]]
    capsys.readouterr()
    profile.events.clear()
    monkeypatch.setattr(cli, "_idle_agents", lambda _loaded: ["carol"])
    monkeypatch.setattr(cli.atm, "_rows", lambda *_a, **_k: [RUNNING_ROW])  # the phase is running
    assert cli.main(["queues", "--phase", "sample"]) == 0 and ("queues", "sample") in profile.events
    output = json.loads(capsys.readouterr().out)
    assert next(iter(output)) == "must_fix"  # errors come first
    assert output == {
        "must_fix": [],
        "report": "complete",
        "running": True,
        "warnings": [],
        "ready": ["a"],
        "assigned": ["b"],
        "in_flight": ["c"],
        "blocked": ["d"],
        "next_actions": [["atm", "send", "dev", "work"]],
        "idle_agents": ["carol"],
    }
    assert ("validate", "sample") in profile.events  # queues runs the verify check
    assert len(sent) == 2 + len(DISABLE) + 1  # queues runs none of the commands its method returns


def test_phase_naming_an_uninstalled_profile_gets_one_error_with_the_install_command(tmp_path, monkeypatch, capsys):
    cfg = config(tmp_path)
    cfg.plugin.profile = "absent"
    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kwargs: cfg)
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)  # phase commands run in a checkout
    for name in ("start", "verify", "console", "cron"):
        assert cli.main([name, "--phase", "sample"]) == 1
        error = capsys.readouterr().err
        assert error.count("\n") == 1 and "plugin=absent" in error and "`atm-bd install absent`" in error
    assert cli.main(["queues", "--phase", "sample"]) == 0  # queues reports it as an error to fix
    captured = capsys.readouterr()
    output = json.loads(captured.out)
    (error,) = output["must_fix"]
    assert "plugin=absent" in error and "`atm-bd install absent`" in error
    assert output["report"] == cli.INCOMPLETE and captured.err == f"{error}\n{cli.INCOMPLETE}\n"


def test_default_console_says_not_implemented_and_fails(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli.plugins, "profile_root", lambda _name: tmp_path / "profile-assets")
    cfg = config(tmp_path)
    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kwargs: cfg)
    monkeypatch.setattr(cli.plugins, "resolve", lambda _name, _repo: CoreProfile())
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli, "_idle_agents", lambda _loaded: [])
    monkeypatch.setattr(cli, "_preflight", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(cli, "_idle_agents", lambda _loaded: [])
    monkeypatch.setattr(cli, "assign_actions", lambda *_args, **_kwargs: ([], []))
    monkeypatch.setattr(cli.atm, "_rows", lambda *_a, **_k: [RUNNING_ROW])  # the phase is running
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)  # phase commands run in a checkout
    assert cli.main(["console", "--phase", "sample"]) == 1
    assert capsys.readouterr().out == "console: not implemented for stub\n"
    sent = []
    monkeypatch.setattr(atm, "_run", lambda args, *_: sent.append(args))
    assert cli.main(["cron", "--phase", "sample"]) == 0 and cli.main(["queues", "--phase", "sample"]) == 0
    lists = ("must_fix", "warnings", "ready", "assigned", "in_flight", "blocked", "next_actions", "idle_agents")
    empty = {name: [] for name in lists} | {"report": "complete", "running": True}
    assert json.loads(capsys.readouterr().out) == empty and sent == []  # the core defaults send nothing


def test_version_prints_the_package_version_and_exits_zero(capsys):
    with pytest.raises(SystemExit) as exit_status:
        cli.main(["--version"])
    assert exit_status.value.code == 0
    assert capsys.readouterr().out == f"atm-bd {atm_bd.__version__}\n"


def test_profiles_lists_each_installed_profile_and_its_version(capsys):
    assert cli.main(["profiles"]) == 0
    assert capsys.readouterr().out == f"atm-bd-lite {atm_bd.__version__}\n"


def test_cli_requires_phase_and_forwards_start_override(tmp_path, monkeypatch):
    with pytest.raises(SystemExit):
        cli.main(["start"])
    monkeypatch.setattr(cli, "_config", lambda *_: (config(tmp_path), tmp_path))
    calls, original = [], cli.start
    cli.start = lambda phase_name, *, override=False, argv=(): calls.append((phase_name, override, argv))  # type: ignore[assignment]
    try:
        assert cli.main(["start", "--phase", "sample", "--override", "--extra"]) == 0
    finally:
        cli.start = original  # type: ignore[assignment]
    assert calls == [("sample", True, ["--extra"])]


@pytest.mark.parametrize(
    "old",
    [
        '[[hooks]]\nname = "task.close"\n',
        '[[cron]]\nname = "lite"\n',
        "",
    ],
)
def test_old_format_phase_file_is_refused_with_the_exact_remedy(tmp_path, old):
    profile = "atm-bd-lite" if old else "atm_bd_lite:PhaseProfile"
    path = tmp_path / ".atm-bd" / "phase-sample.toml"
    path.parent.mkdir()
    path.write_text(f'phase = "sample"\nteam = "t"\nphase-lead = "lead"\n{old}[plugin]\nprofile = "{profile}"\n')
    refusal = phase.load(tmp_path, "sample")
    assert isinstance(refusal, Refusal) and refusal.id == ErrorId.PHASE_CONFIG_INVALID
    assert 'delete [[hooks]] and [[cron]], set profile = "<name>"' in refusal.message(Hook.START)


def test_phase_file_template_is_accepted_by_shared_parser():
    root = Path(__file__).resolve().parents[4]
    loaded = load_phase_config(str(root / "docs/atm-bd/phase-template.toml"))
    assert isinstance(loaded, PhaseConfig)
    assert loaded.plugin.profile == "example-profile"
    assert loaded.phase_lead == "example-lead"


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


def test_team_role_read_allows_roster_call_above_old_timeout(tmp_path):
    from atm_bd import COMMAND_TIMEOUT_SECONDS

    def runner(args, **kwargs):
        assert args == ["atm", "members", "--team", "test-team", "--json"]
        assert 2.77 < kwargs["timeout"] == COMMAND_TIMEOUT_SECONDS
        # The injected process result represents a successful 2.77-second CLI call.
        return subprocess.CompletedProcess(args, 0, '{"members": []}', "")

    assert atm.read_team_roles("test-team", "sample", tmp_path, runner) == {}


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
    with pytest.raises(CommandFailure) as caught:
        cli.start("sample", cwd=tmp_path)
    assert "REQUEST_INVALID" in str(caught.value)
    assert "Run atm-bd start as phase-lead" in str(caught.value)


def test_start_accepts_qualified_lead(tmp_path, monkeypatch):
    monkeypatch.setenv("ATM_IDENTITY", "phase-lead@test-team")
    monkeypatch.setattr(cli.phase, "load", lambda *_: config(tmp_path))
    monkeypatch.setattr(cli.plugins, "resolve", lambda _name, _repo: StubProfile())
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: Refusal(ErrorId.ATM_UNAVAILABLE, reason="stop"))
    with pytest.raises(CommandFailure, match="ATM_UNAVAILABLE"):
        cli.start("sample", cwd=tmp_path)


def test_compile_refuses_missing_profile(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)  # phase commands run in a checkout
    assert cli.main(["compile", "missing"]) == 1
    assert "PLUGIN_UNAVAILABLE" in capsys.readouterr().err


RUNNING_ROW = {"active": True, "team": "test-team", "phase": "sample"}
QUEUES_REMEDY = (
    ". Resolve the plug-in findings, then retry atm-bd queues. You are the phase-lead: fix the errors immediately."
)


def test_queues_reports_each_verify_finding_and_still_prints_the_queues(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli.plugins, "profile_root", lambda _name: tmp_path / "profile-assets")
    cfg = config(tmp_path)

    class Flagged(CoreProfile):
        def validate(self, ctx):
            return [Finding("blocked-1", True), Finding("info", False)]

    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kwargs: cfg)
    monkeypatch.setattr(cli.plugins, "resolve", lambda _name, _repo: Flagged())
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli, "_idle_agents", lambda _loaded: [])
    monkeypatch.setattr(cli, "assign_actions", lambda *_args, **_kwargs: ([], []))
    monkeypatch.setattr(cli.atm, "_rows", lambda *_a, **_k: [RUNNING_ROW])  # the phase is running
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)  # phase commands run in a checkout
    assert cli.main(["queues", "--phase", "sample"]) == 0
    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert output["ready"] == [] and output["must_fix"] == [
        f"PLUGIN_FINDINGS: finding=blocked-1, blocking=true{QUEUES_REMEDY}",
        f"PLUGIN_FINDINGS: {QUEUES_REMEDY[2:]}",
    ]
    info = f"PLUGIN_FINDINGS: finding=info, blocking=false{QUEUES_REMEDY}"
    assert output["warnings"] == [info]  # non-blocking: a warning, not a must-fix error
    assert captured.err.splitlines() == [output["must_fix"][0], info, output["must_fix"][1], cli.INCOMPLETE]
    assert list(output)[:3] == ["must_fix", "report", "running"] and output["report"].startswith("INCOMPLETE: ")


def test_idle_agents_are_team_members_with_no_assigned_or_active_task(tmp_path, monkeypatch):
    monkeypatch.setattr(cli.plugins, "resolve", lambda _name, _repo: StubProfile())
    loaded = profile._load_profile(config(tmp_path), tmp_path)
    members = [{"name": name} for name in ("alice", "bob", "carol", "dave")]
    monkeypatch.setattr(cli.atm, "_members", lambda *_: members)
    tasks = [
        TaskFact("t1", "alice", TaskState.ASSIGNED, None),
        TaskFact("t2", "bob", TaskState.ACTIVE, None),
        TaskFact("t3", "carol", TaskState.COMPLETE, None),
    ]
    monkeypatch.setattr(cli, "collect_tasks", lambda repo, beads, team: tasks if team == "test-team" else [])
    assert cli._idle_agents(loaded) == ["carol", "dave"]


def _queues_wired(tmp_path, monkeypatch, findings):
    monkeypatch.setattr(cli.plugins, "profile_root", lambda _name: tmp_path / "profile-assets")

    class Flagged(CoreProfile):
        def validate(self, ctx):
            return findings

    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kwargs: config(tmp_path))
    monkeypatch.setattr(cli.plugins, "resolve", lambda _name, _repo: Flagged())
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli, "_idle_agents", lambda _loaded: [])
    monkeypatch.setattr(cli, "assign_actions", lambda *_args, **_kwargs: ([], []))
    monkeypatch.setattr(cli.atm, "_members", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(cli, "_idle_agents", lambda _loaded: [])
    monkeypatch.setattr(cli.atm, "_rows", lambda *_a, **_k: [RUNNING_ROW])  # the phase is running
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)  # phase commands run in a checkout


def test_queues_with_only_non_blocking_findings_is_complete(tmp_path, monkeypatch, capsys):
    _queues_wired(tmp_path, monkeypatch, [Finding("info", False)])
    monkeypatch.setattr(cli, "_idle_agents", lambda _loaded: [])
    monkeypatch.setattr(cli.atm, "_rows", lambda *_a, **_k: [RUNNING_ROW])  # the phase is running
    assert cli.main(["queues", "--phase", "sample"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["must_fix"] == [] and output["report"] == "complete" and len(output["warnings"]) == 1


def test_queues_keeps_the_lists_when_idle_agents_cannot_be_computed(tmp_path, monkeypatch, capsys):
    _queues_wired(tmp_path, monkeypatch, [])

    def fail(_loaded):
        raise CommandFailure("ATM_MEMBERS_FAILED: atm members failed")

    monkeypatch.setattr(cli, "_idle_agents", fail)
    assert cli.main(["queues", "--phase", "sample"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["idle_agents"] is None and output["ready"] == []
    remedy = "You are the phase-lead: fix the errors immediately."
    assert output["must_fix"] == [f"ATM_MEMBERS_FAILED: atm members failed {remedy}"]
    assert output["report"] == cli.INCOMPLETE


def test_remedy_names_the_phase_lead_when_the_caller_is_someone_else(tmp_path, monkeypatch, capsys):
    _queues_wired(tmp_path, monkeypatch, [Finding("info", False)])
    monkeypatch.setattr(cli, "_idle_agents", lambda _loaded: [])
    monkeypatch.setattr(cli.atm, "_rows", lambda *_a, **_k: [RUNNING_ROW])  # the phase is running
    monkeypatch.setenv("ATM_IDENTITY", "oversight")
    assert cli.main(["queues", "--phase", "sample"]) == 0
    notify = "The phase-lead must be notified: atm send phase-lead@test-team "
    ask = '"Run atm-bd verify --phase sample and fix issues immediately"'
    assert json.loads(capsys.readouterr().out)["warnings"][0].endswith(notify + ask)


def test_remedy_tells_the_phase_lead_to_fix_the_errors_immediately(tmp_path, monkeypatch, capsys):
    _queues_wired(tmp_path, monkeypatch, [Finding("info", False)])
    monkeypatch.setattr(cli, "_idle_agents", lambda _loaded: [])
    assert cli.main(["queues", "--phase", "sample"]) == 0
    warning = json.loads(capsys.readouterr().out)["warnings"][0]
    assert warning.endswith("You are the phase-lead: fix the errors immediately.")


def test_queues_says_prominently_when_the_phase_is_not_running(tmp_path, monkeypatch, capsys):
    _queues_wired(tmp_path, monkeypatch, [])
    monkeypatch.setattr(cli, "_idle_agents", lambda _loaded: ["carol"])
    rows = {"hook": [RUNNING_ROW], "cron": [RUNNING_ROW | {"active": False}]}  # stop ended the cron
    monkeypatch.setattr(cli.atm, "_rows", lambda kind, *_a, **_k: rows[kind])
    assert cli.main(["queues", "--phase", "sample"]) == 0
    captured = capsys.readouterr()
    output = json.loads(captured.out)
    assert list(output)[:3] == ["must_fix", "report", "running"] and output["running"] is False
    assert output["idle_agents"] == ["carol"]
    assert captured.err.splitlines() == [
        "PHASE NOT RUNNING: phase sample has no active atm cron; run atm-bd start to run it."
    ]


def test_queues_lists_core_dispatch_errors_for_a_non_lite_profile(tmp_path, monkeypatch, capsys):
    wire(monkeypatch, tmp_path, StubProfile())
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)  # phase commands run in a checkout
    beads = [{"id": "task-1"}]
    calls = []

    def dispatch(envelope, ready, template_root, assigned_by, *, extra_values):
        calls.append((envelope, ready, template_root, assigned_by, extra_values({})))
        return [], []

    monkeypatch.setattr(cli.Bd, "ready", lambda self, phase: beads)
    monkeypatch.setattr(cli, "assign_actions", dispatch)
    monkeypatch.setattr(cli.atm, "_rows", lambda *_a, **_k: [RUNNING_ROW])
    monkeypatch.setattr(cli, "_idle_agents", lambda _loaded: [])
    assert cli.main(["queues", "--phase", "sample"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["warnings"] == []
    assert report["next_actions"] == [["atm", "send", "dev", "work"]]
    assert calls[0][:4] == (
        {"team": "test-team", "caller": {"identity": "phase-lead"}},
        beads,
        tmp_path / "profile-assets",
        "stub.cron",
    )
    assert calls[0][4] == {"templates": ".atm-bd/stub/templates"}


def test_lite_queues_golden_output_without_profile_queue_warnings(tmp_path, monkeypatch, capsys):
    cfg = config(tmp_path)
    cfg.plugin.profile = "atm-bd-lite"
    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kwargs: cfg)
    monkeypatch.setattr(cli.plugins, "resolve", lambda _name, _repo: atm_bd_lite.PhaseProfile())
    monkeypatch.setattr(cli, "_preflight", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(cli.Bd, "ready", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(cli, "assign_actions", lambda *_args, **_kwargs: ([], []))
    monkeypatch.setattr(cli.atm, "_rows", lambda *_args, **_kwargs: [RUNNING_ROW])
    monkeypatch.setattr(cli, "_idle_agents", lambda _loaded: [])
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)  # phase commands run in a checkout

    assert cli.main(["queues", "--phase", "sample"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "must_fix": [],
        "report": "complete",
        "running": True,
        "warnings": [],
        "ready": [],
        "assigned": [],
        "in_flight": [],
        "blocked": [],
        "next_actions": [],
        "idle_agents": [],
    }


def test_repo_profile_override_drives_start_and_verify(tmp_path, monkeypatch):
    from atm_bd import plugins

    real_resolve = plugins.resolve
    wire(monkeypatch, tmp_path, StubProfile())
    monkeypatch.setattr(plugins, "resolve", real_resolve)
    monkeypatch.setattr(plugins, "specs", lambda: {"stub": "atm_bd.profile:CoreProfile"})
    monkeypatch.setattr(Bd, "plan_beads", lambda *_: pytest.fail("override must replace the plan read"))
    (tmp_path / ".atm-bd").mkdir(exist_ok=True)
    (tmp_path / ".atm-bd" / "phase-sample.toml").write_text('phase = "sample"\nteam = "test-team"\n')
    folder = tmp_path / ".atm-bd" / "stub"
    folder.mkdir(parents=True)
    (folder / "stub.toml").write_text('implementation = "custom:Custom"\n')
    (folder / "custom.py").write_text(
        "from atm_bd.profile import CoreProfile\n"
        "class Custom(CoreProfile):\n"
        " def validate(self, ctx):\n"
        '  with (ctx.beads_repo / "calls").open("a") as f: f.write("validate\\n")\n'
        "  return []\n"
        " def start(self, ctx):\n"
        '  with (ctx.beads_repo / "calls").open("a") as f: f.write("start\\n")\n'
        "  return []\n"
    )
    cli.start("sample", cwd=tmp_path)
    cli.verify("sample", cwd=tmp_path)
    assert (tmp_path / "calls").read_text().splitlines() == ["validate", "start", "validate"]


def test_lite_validation_calls_core(monkeypatch, tmp_path):
    sentinel = [Finding("core finding", False)]
    monkeypatch.setattr(atm_bd_lite, "require_skills", lambda _repo: None)
    monkeypatch.setattr(CoreProfile, "validate", lambda self, ctx: sentinel)
    monkeypatch.setattr(atm_bd_lite.phase, "_raw", lambda _: {})
    assert (
        atm_bd_lite.PhaseProfile().validate(SimpleNamespace(beads_repo=tmp_path, config=SimpleNamespace(phase="p")))
        == sentinel
    )


def test_dispatch_uses_installed_profile_template_root(tmp_path, monkeypatch):
    from atm_bd import cron_collect

    assets = tmp_path / "installed" / "assets"
    references = assets / "references"
    references.mkdir(parents=True)
    (assets / "profile.toml").write_text('name = "stub"\n')
    (references / "work.xml.j2").write_text("---\nrequired_variables: [task_id]\n---\n{{ task_id }}\n")
    bead = {"id": "x-phase-p.1", "assignee": "worker", "metadata": {"template": "references/work.xml.j2"}}
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"stub": assets})
    monkeypatch.setattr(cli.Bd, "ready", lambda *_: [bead])
    monkeypatch.setattr(
        cron_collect, "_atm", lambda args, *_: {"members": [{"name": "worker"}]} if args[0] == "members" else []
    )
    loaded = SimpleNamespace(
        config=SimpleNamespace(phase="p", team="team", plugin=SimpleNamespace(profile="stub")),
        context=SimpleNamespace(beads_repo=tmp_path, identity="lead"),
    )
    assert cli._dispatch_warnings(loaded) == []


def test_profile_named_bead_model_and_base_fallback(tmp_path, monkeypatch):
    from atm_bd import cli
    from atm_bd.cron_errors import CommandFailure

    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (tmp_path / "profile.toml").write_text('[bead_models]\n"stage:dev" = "r7_model:Dev"\n')
    (scripts / "r7_model.py").write_text("from atm_bd.models.beads import Bead\nclass Dev(Bead):\n    ticket: str\n")
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"custom": tmp_path})
    rows = [{"id": "abc-phase-a.1", "parent": "abc-phase-a", "labels": ["stage:dev"]}]
    assert cli._validate_bead_models(rows, root="abc-phase-a") == []
    with pytest.raises(CommandFailure, match="ticket"):
        cli._validate_bead_models(rows, root="abc-phase-a", profile="custom")
    assert cli._validate_bead_models([{**rows[0], "ticket": "T-1"}], root="abc-phase-a", profile="custom") == []
