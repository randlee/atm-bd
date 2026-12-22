from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import atm, plugins, queues_reminder
from atm_bd.command import CommandFailed, Err, Ok, Output, Timeout
from atm_bd.profile import CoreProfile, context
from atm_bd_lite import PhaseProfile


def test_start_registers_queues_reminder_cron_for_every_profile(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    scripts = repo / ".claude/skills/plain/scripts"
    scripts.mkdir(parents=True)
    (scripts / "cron.py").write_text("", encoding="utf-8")
    config = SimpleNamespace(
        phase="sample",
        team="test-team",
        phase_lead="lead",
        external_repo=None,
        plugin=SimpleNamespace(profile="plain", settings={}),
    )
    monkeypatch.setattr(plugins, "registry", dict)
    ctx = context("plain", repo, config)

    commands = CoreProfile().start(ctx)

    assert commands[-2:] == [
        atm.cron_command("plain", "0 * * * * *", scripts / "cron.py", "sample", repo),
        atm.cron_command(
            "queues-reminder",
            "0 */15 * * * *",
            Path(atm.__file__).with_name("queues_reminder.py"),
            "sample-queues",
            repo,
        ),
    ]


def test_stop_ends_every_cron_for_the_phase():
    assert atm.stop_commands("sample") == [
        ["atm", "hook", "disable", "--phase", "sample"],
        ["atm", "cron", "end", "--phase", "sample"],
        ["atm", "cron", "end", "--phase", "sample-queues"],
    ]


def test_reminder_sends_one_exact_message_to_the_phase_lead(tmp_path):
    config = tmp_path / ".atm-bd/phase-sample.toml"
    config.parent.mkdir()
    config.write_text('phase = "sample"\nteam = "test-team"\nphase-lead = "lead"\n', encoding="utf-8")
    calls = []

    def runner(args, fix, **kwargs):
        calls.append((args, kwargs))
        return Ok(Output(0, "Sent"))

    assert queues_reminder.reply({"hook": "cron.tick", "phase": "sample-queues"}, tmp_path, runner) == {
        "result": "pass-through"
    }

    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args == ["atm", "send", "lead", "run atm-bd queues --phase sample"]
    assert kwargs["cwd"] == tmp_path
    assert kwargs["env"]["ATM_TEAM"] == "test-team"
    assert kwargs["timeout_s"] == 2.5


def test_missing_phase_lead_returns_phase_config_invalid_cron_output(tmp_path):
    config = tmp_path / ".atm-bd/phase-sample.toml"
    config.parent.mkdir()
    config.write_text('team = "test-team"\n', encoding="utf-8")
    calls = []
    result = queues_reminder.reply(
        {"hook": "cron.tick", "phase": "sample"}, tmp_path, lambda *args, **kw: calls.append(args)
    )
    assert result == {
        "stop": False,
        "cron-output": [{"kind": "error", "body": "PHASE_CONFIG_INVALID: set phase-lead in .atm-bd/phase-sample.toml"}],
    }
    assert calls == []


def test_cron_stop_does_not_send(tmp_path):
    def runner(*args, **kwargs):
        pytest.fail("sent on stop")

    assert queues_reminder.reply({"hook": "cron.stop", "phase": "sample"}, tmp_path, runner) == {"stop": False}


@pytest.mark.parametrize(
    ("error", "text"),
    [
        (CommandFailed("command_failed", ("atm",), 1, "refused", "f"), "refused"),
        (Timeout("timeout", ("atm",), 2.5, "f"), "timed out after 2.5s"),
    ],
)
def test_send_failures_return_typed_cron_output(tmp_path, error, text):
    config = tmp_path / ".atm-bd/phase-sample.toml"
    config.parent.mkdir()
    config.write_text('team = "test-team"\nphase-lead = "lead"\n', encoding="utf-8")
    calls = []

    def runner(args, fix, **kwargs):
        calls.append((args, kwargs))
        return Err(error)

    result = queues_reminder.reply({"hook": "cron.tick", "phase": "sample"}, tmp_path, runner)
    assert result == {
        "stop": False,
        "cron-output": [
            {"kind": "error", "body": f"QUEUES_REMINDER_SEND_FAILED: atm send: {text}; check atm and retry"}
        ],
    }
    assert len(calls) == 1
    assert calls[0][1]["timeout_s"] == 2.5


def test_registered_modules_define_one_timeout(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    manifest = tmp_path / "manifest"
    manifest.mkdir()
    (manifest / "profile.toml").write_text('[[routes]]\nhook = "task.close"\n', encoding="utf-8")
    monkeypatch.setattr(plugins, "registry", lambda: {"plain": manifest})
    config = SimpleNamespace(
        phase="sample",
        team="test-team",
        phase_lead="lead",
        external_repo=None,
        plugin=SimpleNamespace(profile="plain", settings={}),
    )
    ctx = context("plain", tmp_path, config)
    commands = CoreProfile().start(ctx) + PhaseProfile().start(ctx)
    modules = {Path(cmd[cmd.index("--module") + 1]) for cmd in commands}
    assert {module.name for module in modules} == {"route_hook.py", "queues_reminder.py"}
    for module in modules:
        tree = ast.parse(module.read_text(encoding="utf-8"))
        assignments = []
        for node in tree.body:
            targets = (
                node.targets
                if isinstance(node, ast.Assign)
                else [node.target]
                if isinstance(node, ast.AnnAssign)
                else []
            )
            if any(isinstance(target, ast.Name) and target.id == "TIMEOUT_MS" for target in targets):
                assignments.append(node)
        assert len(assignments) == 1, module
        assert ast.literal_eval(assignments[0].value) == 2500
