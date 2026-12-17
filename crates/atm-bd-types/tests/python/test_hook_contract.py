"""Controlled checks of the shared ATM module contract."""

import subprocess
import sys
from pathlib import Path

import pytest
from atm_bd import route_hook, transaction_compiler
from atm_bd.hook_contract import exercise


def test_compiler_refuses_invalid_hook_and_cron_timeouts(tmp_path):
    (tmp_path / "profile.toml").write_text('name = "fixture"\ncron = "cron.py"\n[hooks]\n"task.start" = "hook.py"\n')
    (tmp_path / "roles.toml").write_text("[roles]\n")
    (tmp_path / "hook.py").write_text("OTHER = 1\n")
    (tmp_path / "cron.py").write_text("TIMEOUT_MS = 10\n")
    issues = transaction_compiler.compile_transactions(tmp_path)["issues"]
    assert any(i["where"] == "hook.py" and "TIMEOUT_MS" in i["message"] for i in issues)
    assert any(i["where"] == "cron.py" and "CRON_TIMEOUT_MS" in i["message"] for i in issues)


def test_helper_drives_router_and_rejects_argv_cron(tmp_path):
    phase = tmp_path / ".atm-bd/phase-lite.toml"
    phase.parent.mkdir()
    phase.write_text('[plugin]\nprofile = "sample"\n')
    helper = tmp_path / ".claude/skills/atm-beads/scripts/profile-python.py"
    helper.parent.mkdir(parents=True)
    helper.write_text(f"def selected(repo, profile): return {sys.executable!r}\n")
    cron = tmp_path / "cron.py"
    cron.write_text(
        'import json, sys\nhook = json.load(sys.stdin)["hook"]\nprint(json.dumps({"stop": False} if hook == "cron.stop" else {"result": "pass-through"}))\n'
    )
    exercise(Path(route_hook.__file__), tmp_path, cron)
    wrong = tmp_path / "wrong.py"
    wrong.write_text(
        'import json, sys\nhook = sys.argv[1]\nprint(json.dumps({"success": True} if hook == "doctor" else {"result": "pass-through"} if hook == "task.start" else {"stop": bool(sys.argv[2])}))\n'
    )
    with pytest.raises(subprocess.CalledProcessError):
        exercise(wrong, tmp_path, cron)


def test_verify_preflight_refuses_invalid_registered_module(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from atm_bd import cli
    from atm_bd.cron_errors import CommandFailure

    (tmp_path / "profile.toml").write_text('[hooks]\n"task.start" = "hook.py"\n')
    (tmp_path / "hook.py").write_text("VALUE = 1\n")
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"fixture": tmp_path})
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    config = SimpleNamespace(plugin=SimpleNamespace(profile="fixture"), phase_lead="lead", team="team", phase="sample")
    loaded = SimpleNamespace(config=config, context=SimpleNamespace(beads_repo=tmp_path))
    with pytest.raises(CommandFailure, match=r"HOOK_CONTRACT_INVALID: hook.py: TIMEOUT_MS"):
        cli._preflight(loaded, override=False, command="verify")
