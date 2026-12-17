from __future__ import annotations

import ast
import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

from atm_bd import profile as core_profile
from atm_bd_lite import PhaseProfile


def test_lite_registers_core_router_and_cron_module(tmp_path):
    phase_file = tmp_path / ".atm-bd/phase-lite.toml"
    phase_file.parent.mkdir()
    phase_file.write_text('phase = "lite"\n')
    cfg = SimpleNamespace(
        phase="lite",
        plugin=SimpleNamespace(profile="atm-bd-lite", settings={}),
        team="team",
        phase_lead="lead",
        external_repo=None,
    )
    ctx = core_profile.context("atm-bd-lite", tmp_path, cfg)
    commands = PhaseProfile().start(ctx)
    route = Path(__import__("atm_bd").__file__).with_name("route_hook.py")
    hooks = [
        command for command in commands if "hook" in command and "register" in command
    ]
    assert len(hooks) == 3
    assert all(
        command[command.index("--module") + 1] == str(route) for command in hooks
    )
    cron = next(
        command for command in commands if command[:3] == ["atm", "cron", "start"]
    )
    assert cron[cron.index("--module") + 1] == str(route)
    assert cron[cron.index("--arg") + 1].endswith("atm-bd-cron-impl.py")


def test_atm_accepts_route_hook_timeouts_in_an_isolated_home(tmp_path):
    atm = os.environ.get("ATM_TEST_ATM") or shutil.which("atm")
    if not atm:
        import pytest

        pytest.skip("ATM_TEST_ATM or atm on PATH is required")

    route = Path(__import__("atm_bd").__file__).with_name("route_hook.py").resolve()
    profile = Path(__file__).resolve().parents[1]
    assignments = [
        (target.id, node.value.value)
        for node in ast.parse(route.read_text()).body
        if isinstance(node, ast.Assign)
        and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, int)
        for target in node.targets
    ]
    assert [value for name, value in assignments if name == "TIMEOUT_MS"] == [2500]
    assert [value for name, value in assignments if name == "CRON_TIMEOUT_MS"] == [
        30000
    ]

    runtime = tmp_path / "runtime"
    runtime.mkdir(mode=0o700)
    phase = "d9-r2-probe"
    env = {
        **os.environ,
        "HOME": str(tmp_path),
        "ATM_HOME": str(tmp_path / "atm-home"),
        "XDG_RUNTIME_DIR": str(runtime),
        "ATM_TEAM": "atm-bd",
        "ATM_IDENTITY": "ledger",
    }

    def run(*args):
        return subprocess.run(
            [atm, *args],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    try:
        registered = run(
            "hook",
            "register",
            "task.close",
            "--module",
            str(route),
            "--phase",
            phase,
            "--cwd",
            str(tmp_path),
            "--json",
        )
        assert registered.returncode == 0, registered.stderr
        cron = run(
            "cron",
            "start",
            "lite",
            "--cron",
            "0 0 0 1 1 * 2099",
            "--module",
            str(route),
            "--phase",
            phase,
            "--until-hook",
            "--arg",
            str(profile / "scripts/atm-bd-cron-impl.py"),
            "--cwd",
            str(tmp_path),
        )
        assert cron.returncode == 0, cron.stderr
    finally:
        run("cron", "end", "--phase", phase, "lite")
        run("hook", "disable", "--phase", phase)
