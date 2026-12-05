"""Controlled end-to-end checks of the generated profile skeleton."""

from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path

import pytest
from atm_bd import atm, cli, plugins

SCRIPT = Path(__file__).resolve().parents[1] / "new-profile.py"


def generate(tmp_path: Path, name: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--", name],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("name", ["../escape", "Bad", "a--b", "-bad", "a/b"])
def test_rejects_invalid_names_without_creating_a_profile(tmp_path, name):
    result = generate(tmp_path, name)
    assert result.returncode != 0
    assert "name must use lowercase" in result.stderr
    assert list(tmp_path.iterdir()) == []


def test_refuses_to_overwrite_an_existing_directory(tmp_path):
    target = tmp_path / "demo"
    target.mkdir()
    (target / "keep").write_text("preserve")
    result = generate(tmp_path, "demo")
    assert result.returncode != 0 and "destination already exists" in result.stderr
    assert (target / "keep").read_text() == "preserve"


def test_generated_profile_installs_verifies_starts_and_stops(
    tmp_path, monkeypatch, capsys
):
    result = generate(tmp_path, "demo-profile")
    assert result.returncode == 0, result.stderr
    source = tmp_path / "demo-profile" / "src"
    monkeypatch.syspath_prepend(str(source))
    profile = importlib.import_module("demo_profile").PhaseProfile()
    monkeypatch.setattr(plugins, "profiles", lambda: ({"demo-profile": profile}, []))
    monkeypatch.setattr(plugins, "require_cache", lambda: None)
    repo = tmp_path / "repo"
    repo.mkdir()
    plugins.install("demo-profile", repo)
    skill = repo / ".claude/skills/demo-profile"
    assert (skill / "profile.toml").is_file()
    (repo / ".atm-bd/phase-sample.toml").write_text(
        'phase = "sample"\nteam = "test-team"\nphase-lead = "lead"\n'
        'integration_branch = "main"\n[plugin]\nprofile = "demo_profile:PhaseProfile"\nroot = "root"\n'
    )
    monkeypatch.setenv("ATM_IDENTITY", "lead")
    monkeypatch.setattr(atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli, "_validate_beads", lambda *_: None)
    calls = []
    monkeypatch.setattr(
        atm,
        "register_hook",
        lambda *args, **_kw: calls.append(("hook", args[2])) or None,
    )
    monkeypatch.setattr(
        atm, "start_cron", lambda *args, **_kw: calls.append(("cron", args[2])) or None
    )
    monkeypatch.setattr(
        atm, "disable_phase", lambda *args: calls.append(("stop", args[1])) or None
    )
    cli.verify("sample", cwd=repo)
    cli.start("sample", cwd=repo)
    cli.stop("sample", cwd=repo)
    assert capsys.readouterr().out == "phase sample: valid\n"
    assert calls == [
        ("hook", "task.assign"),
        ("hook", "task.start"),
        ("hook", "task.close"),
        ("cron", "demo-profile"),
        ("stop", "sample"),
    ]


def test_generated_hook_stubs_return_not_applicable(tmp_path):
    import json

    result = generate(tmp_path, "demo-profile")
    assert result.returncode == 0, result.stderr
    scripts = (
        tmp_path / "demo-profile/src/demo_profile/assets/skills/demo-profile/scripts"
    )
    for hook in ("assign", "start", "close"):
        envelope = {
            "schema_version": "1.0.0",
            "hook": f"task.{hook}",
            "team": "team",
            "phase": "phase",
            "caller": {"identity": "agent", "team": "team", "host": None},
            "custom": {},
            "request": {
                "home_dir": str(tmp_path),
                "current_dir": str(tmp_path),
                "caller_identity": "agent",
                "caller_team": "team",
                "to": None,
                "message_source": {"Inline": ""},
                "requires_ack": False,
                "task_id": "task-1",
                "task_op": {"op": "close", "outcome": "completed"}
                if hook == "close"
                else None,
                "dry_run": False,
            },
        }
        executed = subprocess.run(
            [sys.executable, str(scripts / f"demo_profile_{hook}.py")],
            input=json.dumps(envelope),
            capture_output=True,
            text=True,
            check=False,
        )
        assert executed.returncode == 0, executed.stderr
        assert json.loads(executed.stdout) == {"result": "not-applicable"}
