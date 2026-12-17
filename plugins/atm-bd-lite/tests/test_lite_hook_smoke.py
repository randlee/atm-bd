from __future__ import annotations

import ast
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


def test_route_hook_declares_timeout_constants():
    route = Path(__import__("atm_bd").__file__).with_name("route_hook.py").resolve()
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
