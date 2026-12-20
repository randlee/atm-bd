from __future__ import annotations

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import atm, plugins
from atm_bd.profile import CoreProfile, context
from atm_bd.queues_reminder import send_reminder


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
            "queues-reminder", "0 */15 * * * *", Path(atm.__file__).with_name("queues_reminder.py"), "sample", repo
        ),
    ]


def test_stop_ends_every_cron_for_the_phase():
    assert atm.stop_commands("sample") == [
        ["atm", "hook", "disable", "--phase", "sample"],
        ["atm", "cron", "end", "--phase", "sample"],
    ]


def test_reminder_sends_one_exact_message_to_the_phase_lead(tmp_path):
    config = tmp_path / ".atm-bd/phase-sample.toml"
    config.parent.mkdir()
    config.write_text('phase = "sample"\nteam = "test-team"\nphase-lead = "lead"\n', encoding="utf-8")
    calls = []

    def runner(args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 0, "Sent", "")

    send_reminder("sample", tmp_path, runner)

    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args == ["atm", "send", "lead", "run atm-bd queues --phase sample"]
    assert kwargs["cwd"] == tmp_path
    assert kwargs["env"]["ATM_TEAM"] == "test-team"


def test_missing_phase_lead_raises_typed_error_with_remedy(tmp_path):
    config = tmp_path / ".atm-bd/phase-sample.toml"
    config.parent.mkdir()
    config.write_text('phase = "sample"\nteam = "test-team"\n', encoding="utf-8")

    with pytest.raises(ValueError, match="PHASE_CONFIG_INVALID: set phase-lead"):
        send_reminder("sample", tmp_path)
