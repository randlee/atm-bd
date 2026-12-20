from __future__ import annotations

import tomllib

from .hook_support import ROOT


def test_profile_uses_core_router_for_each_task_hook():
    profile = tomllib.loads((ROOT / "profile.toml").read_text())
    assert profile["hooks"] == {
        hook: "atm_bd/route_hook.py"
        for hook in ("task.assign", "task.start", "task.close")
    }
    assert all(
        not (ROOT / path).exists()
        for path in (
            "scripts/atm-bd-task-hook.py",
            "scripts/atm-bd-task-start-hook.py",
            "scripts/atm-bd-task-assign-hook.py",
            "scripts/atm-bd-task-hook-impl.py",
            "scripts/atm-bd-task-start-hook-impl.py",
            "scripts/atm_bd_bootstrap.py",
            "scripts/atm_bd_refusal.py",
        )
    )
