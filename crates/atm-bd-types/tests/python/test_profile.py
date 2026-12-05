"""The PhaseProfile contract: loading, command mounting, validate, and the hooks and crons a phase file omits."""

from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import atm, cli, hook, instructions, plugins
from atm_bd_types import ErrorId, Finding, Refusal, load_phase_config
from conftest import StubProfile, request_json, stub_profiles

LITE_PHASE = Path(__file__).resolve().parents[4] / "plugins/atm-bd-lite/tests/fixtures/phase-lite.toml"
REMEDY = f"Install the package that provides {{}} into this interpreter ({sys.executable}), or fix the error above, then retry."


def test_lite_implements_the_whole_contract() -> None:
    profile = plugins.load_profile("atm_bd_lite:PhaseProfile")
    assert (profile.name(), profile.skill()) == ("lite", "atm-bd-lite")
    assert (profile.assets() / profile.roles()["qa"]).is_file()
    assert profile.languages() == [] and profile.commands() == []


def test_unimportable_profile_names_the_cause_and_remedy() -> None:
    with pytest.raises(plugins.ProfileUnavailable) as caught:
        plugins.load_profile("no_such_profile_package:Profile")
    assert str(caught.value) == (
        "PLUGIN_UNAVAILABLE: plugin=no_such_profile_package:Profile, "
        "reason=ModuleNotFoundError: No module named 'no_such_profile_package' "
        + REMEDY.format("no_such_profile_package:Profile")
    )


def test_profile_missing_methods_is_refused_with_their_names(monkeypatch) -> None:
    partial = SimpleNamespace(Profile=type("Profile", (), {"name": lambda _self: "partial"}))
    monkeypatch.setattr(plugins.importlib, "import_module", lambda _name: partial)
    with pytest.raises(plugins.ProfileUnavailable) as caught:
        plugins.load_profile("partial:Profile")
    missing = ", ".join(method for method in plugins.PROFILE_METHODS if method != "name")
    assert str(caught.value) == (
        f"PLUGIN_UNAVAILABLE: plugin=partial:Profile, reason=missing PhaseProfile methods: {missing} "
        + REMEDY.format("partial:Profile")
    )


def test_broken_and_duplicate_entry_points_are_skipped_and_named(monkeypatch) -> None:
    entries = [
        SimpleNamespace(name="broken", value="no_such_profile_package:Profile"),
        SimpleNamespace(name="atm-bd-lite", value="other:Profile"),
    ]
    monkeypatch.setattr(plugins, "entry_points", lambda group: entries if group == "atm_bd.plugins" else [])
    loaded, skipped = plugins.profiles()
    assert list(loaded) == ["atm-bd-lite"]
    assert [error.refusal.message() for error in skipped] == [
        (
            "PLUGIN_UNAVAILABLE: plugin=broken, reason=no_such_profile_package:Profile: "
            "ModuleNotFoundError: No module named 'no_such_profile_package'"
        ),
        "PLUGIN_UNAVAILABLE: plugin=atm-bd-lite, reason=duplicate plugin name; other:Profile is ignored",
    ]


class CommandProfile(StubProfile):
    def __init__(self, assets: Path, declared: list[tuple[str, str]]) -> None:
        super().__init__(assets)
        self.declared, self.ran = declared, []

    def commands(self) -> list[tuple[str, str]]:
        return self.declared

    def run_command(self, name: str, argv: list[str]) -> int:
        if name == "boom":
            raise RuntimeError("queue store is locked")
        self.ran.append((name, argv))
        return 7


def test_profile_commands_mount_and_colliding_names_are_skipped_and_named(tmp_path, monkeypatch, capsys) -> None:
    first = CommandProfile(tmp_path, [("queues", "Show the queues"), ("install", "taken by the core")])
    second = CommandProfile(tmp_path, [("queues", "taken by the first profile"), ("doctor", "reserved")])
    monkeypatch.setattr(plugins, "profiles", lambda: ({"orchestration": first, "other": second}, []))
    assert cli.main(["queues", "--phase", "bo"]) == 7
    assert first.ran == [("queues", ["--phase", "bo"])] and second.ran == []
    assert capsys.readouterr().err.splitlines() == [
        (
            "warning: PLUGIN_UNAVAILABLE: plugin=orchestration, reason=command 'install' is already provided by atm-bd; "
            "it is not mounted Rename the command in orchestration."
        ),
        (
            "warning: PLUGIN_UNAVAILABLE: plugin=other, reason=command 'queues' is already provided by orchestration; "
            "it is not mounted Rename the command in other."
        ),
        (
            "warning: PLUGIN_UNAVAILABLE: plugin=other, reason=command 'doctor' is already provided by atm-bd; "
            "it is not mounted Rename the command in other."
        ),
    ]


def test_profile_command_exception_is_a_typed_refusal_with_the_cause(tmp_path, monkeypatch, capsys) -> None:
    profile = CommandProfile(tmp_path, [("boom", "Fails")])
    monkeypatch.setattr(plugins, "profiles", lambda: ({"orchestration": profile}, []))
    assert cli.main(["boom"]) != 0
    assert capsys.readouterr().err.strip() == (
        "PLUGIN_UNAVAILABLE: plugin=orchestration, reason=RuntimeError: queue store is locked "
        "`atm-bd boom` is provided by orchestration; fix the error above or report it to that plugin."
    )


class RegisteringProfile(StubProfile):
    def hooks(self) -> list:
        return load_phase_config(str(LITE_PHASE)).hooks

    def crons(self) -> list:
        return load_phase_config(str(LITE_PHASE)).cron


def _registrations(monkeypatch, tmp_path: Path, phase_text: str) -> list[tuple]:
    path = tmp_path / "phase-lite.toml"
    path.write_text(phase_text, encoding="utf-8")
    calls: list[tuple] = []
    monkeypatch.setattr(atm, "validate_phase", lambda *_: None)
    monkeypatch.setattr(plugins, "load_profile", lambda _spec: RegisteringProfile(tmp_path, skill="atm-bd-lite"))
    monkeypatch.setattr(
        atm, "register_hook", lambda _team, _phase, hook, module, _cwd, skill: calls.append((hook, module, skill))
    )
    monkeypatch.setattr(
        atm,
        "start_cron",
        lambda _team, _phase, name, expression, module, stop, _cwd, skill: calls.append(
            (name, expression, module, stop, skill)
        ),
    )
    assert atm.register_phase(load_phase_config(str(path)), tmp_path) is None
    return calls


def test_phase_file_without_hook_tables_registers_the_profiles_hooks_and_crons(tmp_path, monkeypatch) -> None:
    text = LITE_PHASE.read_text(encoding="utf-8")
    without = text[: text.index("[[hooks]]")] + text[text.index("[plugin]") :]
    expected = [
        ("task.assign", "atm-bd-task-assign-hook", "atm-bd-lite"),
        ("task.start", "atm-bd-task-start-hook", "atm-bd-lite"),
        ("task.close", "atm-bd-task-hook", "atm-bd-lite"),
        ("lite", "0 * * * * *", "atm-bd-cron", "atm cron stop lite", "atm-bd-lite"),
    ]
    assert _registrations(monkeypatch, tmp_path, without) == expected
    assert _registrations(monkeypatch, tmp_path, text) == expected


def test_phase_file_hook_tables_win_over_the_profile(tmp_path, monkeypatch) -> None:
    text = LITE_PHASE.read_text(encoding="utf-8").replace('"atm-bd-task-hook"', '"my-close-hook"')
    assert ("task.close", "my-close-hook", "atm-bd-lite") in _registrations(monkeypatch, tmp_path, text)


def test_lite_profile_declares_what_its_phase_file_declares() -> None:
    profile, config = plugins.load_profile("atm_bd_lite:PhaseProfile"), load_phase_config(str(LITE_PHASE))
    assert [(h.name, h.module, h.timeout_ms) for h in profile.hooks()] == [
        (h.name, h.module, h.timeout_ms) for h in config.hooks
    ]
    assert [(c.name, c.expression, c.module, c.stop) for c in profile.crons()] == [
        (c.name, c.expression, c.module, c.stop) for c in config.cron
    ]


class ValidatingProfile(StubProfile):
    def validate(self, ctx) -> list:
        self.seen = ctx
        return self.findings


def _validate(monkeypatch, tmp_path: Path, findings: list) -> tuple[int, ValidatingProfile]:
    config = SimpleNamespace(
        phase="sample",
        team="test-team",
        phase_lead="lead",
        external_repo=None,
        plugin=SimpleNamespace(profile=SimpleNamespace(package="stub", class_name="Profile"), settings={}),
    )
    profile = ValidatingProfile(tmp_path)
    profile.findings = findings
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli.phase, "load", lambda *_args, **_kw: config)
    monkeypatch.setattr(atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(atm, "validate_phase", lambda *_: None)
    monkeypatch.setattr(cli, "_check_installed_version", lambda *_args, **_kw: None)
    monkeypatch.setattr(cli, "_validate_beads", lambda *_: None)
    monkeypatch.setattr(atm, "register_phase", lambda *_: pytest.fail("validate must not register anything"))
    stub_profiles(monkeypatch, {})
    monkeypatch.setattr(plugins, "load_profile", lambda _spec: profile)
    return cli.main(["validate", "--phase", "sample"]), profile


def test_validate_subcommand_runs_the_profiles_validate_without_starting(tmp_path, monkeypatch, capsys) -> None:
    code, profile = _validate(monkeypatch, tmp_path, [Finding("STUB_NOTE", False)])
    assert code == 0 and profile.seen.team == "test-team" and profile.seen.beads_repo == tmp_path.resolve()
    captured = capsys.readouterr()
    assert captured.out == "phase sample: valid\n"
    assert captured.err == "Finding STUB_NOTE (blocking=false)\n"


def test_validate_subcommand_refuses_a_blocking_finding(tmp_path, monkeypatch, capsys) -> None:
    code, _profile = _validate(monkeypatch, tmp_path, [Finding("STUB_NOTE", True)])
    assert code != 0
    assert "PLUGIN_FINDINGS" in capsys.readouterr().err


def test_install_runs_the_profiles_install_after_the_copy_and_reports_its_refusal(tmp_path, monkeypatch) -> None:
    source, repo = tmp_path / "plugin", tmp_path / "repo"
    (source / "skills/example").mkdir(parents=True)
    (source / "skills/example/SKILL.md").write_text("skill", encoding="utf-8")
    repo.mkdir()
    monkeypatch.setattr(plugins, "require_cache", lambda: None)
    profile = stub_profiles(monkeypatch, {"example": source})["example"]
    seen: list[bool] = []
    profile.install = lambda target: seen.append((target / ".claude/skills/example/SKILL.md").is_file())
    plugins.install("example", repo)
    assert seen == [True]
    profile.install = lambda _target: Refusal(ErrorId.PLUGIN_UNAVAILABLE, plugin="example", reason="no config")
    with pytest.raises(ValueError) as caught:
        plugins.install("example", repo)
    assert str(caught.value) == (
        "PLUGIN_UNAVAILABLE: plugin=example, reason=no config Fix the cause above, then retry `atm-bd install example`."
    )


def test_installing_a_broken_plugin_prints_the_typed_refusal_and_cause(tmp_path, monkeypatch, capsys) -> None:
    entries = [SimpleNamespace(name="broken", value="no_such_profile_package:Profile")]
    monkeypatch.setattr(plugins, "entry_points", lambda group: entries if group == "atm_bd.plugins" else [])
    assert cli.main(["install", "broken", "--repo", str(tmp_path)]) != 0
    assert capsys.readouterr().err.splitlines()[-1] == (
        "PLUGIN_UNAVAILABLE: plugin=broken, reason=no_such_profile_package:Profile: "
        "ModuleNotFoundError: No module named 'no_such_profile_package' " + REMEDY.format("broken")
    )


def test_task_hook_installed_before_the_trait_is_refused_with_the_reinstall_command(tmp_path) -> None:
    class LiteProfile:  # the class atm-bd 0.24 installed into the repo's skill scripts
        def verify_dev_evidence(self, _req, _bead):
            return None

    raw = request_json("task.close", "", {"op": "close", "outcome": "completed"})
    reply = json.loads(hook.run(LiteProfile(), raw, tmp_path))
    missing = ", ".join(method for method in plugins.PROFILE_METHODS if method != "verify_dev_evidence")
    assert reply["result"] == "refused"
    assert reply["message"] == (
        "PLUGIN_UNAVAILABLE: Not yours to fix: plugin=LiteProfile, reason=the installed task hook predates this "
        f"atm-bd (missing PhaseProfile methods: {missing}); run: atm-bd install <profile> --repo {tmp_path.resolve()}. "
        "The lead has it."
    )


def test_install_record_written_before_the_trait_still_resolves_roles_and_reinstalls(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(plugins, "require_cache", lambda: None)
    plugins.install("atm-bd-lite", tmp_path)
    record = tmp_path / ".atm-bd/installed.toml"
    new = "skills/atm-bd-lite/roles/quality-mgr.atm-bd.md"
    assert new in record.read_text(encoding="utf-8")
    record.write_text(record.read_text(encoding="utf-8").replace(new, "roles/quality-mgr.atm-bd.md"), encoding="utf-8")
    assert instructions._read_installed(tmp_path)["atm-bd-lite"]["roles"] == {"qa": "roles/quality-mgr.atm-bd.md"}
    plugins.install("atm-bd-lite", tmp_path)
    recorded = tomllib.loads(record.read_text(encoding="utf-8"))["atm-bd"]["plugins"]["atm-bd-lite"]
    assert recorded["roles"] == {"qa": new}
    assert (tmp_path / ".atm-bd-lite/qa/qa-role.md").is_file()


def test_duplicate_profile_hook_is_refused_before_registration(tmp_path, monkeypatch) -> None:
    from atm_bd_types import Hook, PhaseHook

    class DuplicateProfile(StubProfile):
        def hooks(self) -> list:
            hook = PhaseHook(Hook.TASK_CLOSE, "close", 2500)
            return [hook, hook]

    profile = DuplicateProfile(tmp_path)
    monkeypatch.setattr(atm, "_profile", lambda _: profile)
    config = SimpleNamespace(hooks=[], cron=[])
    result = atm.validate_phase(config, tmp_path)
    assert isinstance(result, Refusal)
    assert result.id == ErrorId.PHASE_CONFIG_INVALID
    assert "duplicate hook declarations" in result.message()


def test_lite_registration_script_names_come_from_the_existing_manifest(tmp_path, monkeypatch) -> None:
    profile = plugins.load_profile("atm_bd_lite:PhaseProfile")
    skill = tmp_path / "skills" / "atm-bd-lite"
    skill.mkdir(parents=True)
    (skill / "profile.toml").write_text(
        'name = "lite"\ncron = "scripts/custom-cron.py"\n[hooks]\n"task.close" = "scripts/custom-close.py"\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(profile, "assets", lambda: tmp_path)
    assert [(item.name.as_str(), item.module) for item in profile.hooks()] == [("task.close", "custom-close")]
    assert [(item.name, item.module) for item in profile.crons()] == [("lite", "custom-cron")]


def test_profile_registers_each_hook_and_cron_once_from_its_contract(tmp_path, monkeypatch) -> None:
    import subprocess

    from atm_bd_types import Hook, PhaseCron, PhaseHook

    class ScaffoldProfile(StubProfile):
        def hooks(self) -> list:
            return [PhaseHook(Hook.TASK_CLOSE, "close", 2500)]

        def crons(self) -> list:
            return [PhaseCron("demo", "0 * * * * *", "tick", "atm cron stop demo")]

    scripts = tmp_path / ".claude" / "skills" / "stub-skill" / "scripts"
    scripts.mkdir(parents=True)
    (scripts / "close.py").write_text("TIMEOUT_MS = 2500\n")
    (scripts / "tick.py").write_text("CRON_TIMEOUT_MS = 30000\n")
    monkeypatch.setattr(atm, "_profile", lambda _: ScaffoldProfile(tmp_path))
    calls = []

    def run(args, team, phase, cwd):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(atm, "_run", run)
    config = SimpleNamespace(team="demo", phase="sample", hooks=[], cron=[])
    assert atm.register_phase(config, tmp_path) is None
    assert [args[:3] for args in calls] == [["atm", "hook", "register"], ["atm", "cron", "start"]]
    assert [args[args.index("--module") + 1] for args in calls] == [
        str((scripts / "close.py").resolve()),
        str((scripts / "tick.py").resolve()),
    ]


def test_duplicate_profile_cron_is_refused_before_registration(tmp_path, monkeypatch) -> None:
    from atm_bd_types import PhaseCron

    class DuplicateProfile(StubProfile):
        def crons(self) -> list:
            cron = PhaseCron("demo", "0 * * * * *", "tick", "atm cron stop demo")
            return [cron, cron]

    monkeypatch.setattr(atm, "_profile", lambda _: DuplicateProfile(tmp_path))
    result = atm.validate_phase(SimpleNamespace(hooks=[], cron=[]), tmp_path)
    assert isinstance(result, Refusal)
    assert result.id == ErrorId.PHASE_CONFIG_INVALID
    assert "duplicate cron declarations" in result.message()
