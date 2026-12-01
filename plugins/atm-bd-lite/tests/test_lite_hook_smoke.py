"""In-process entry-point smokes with controlled request and store fakes."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from atm_bd_types import HookReply

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "plugins/atm-bd-lite/scripts"


class FakeRequest:
    def is_phase_task(self) -> bool:
        return False


class FakeStore:
    def show(self, _bead_id: str):
        raise AssertionError("a non-phase request must not read beads")


class FakePhaseFiles:
    def load(self, _path: str):
        raise AssertionError("a non-phase request must not read phase files")


def load_script(name: str):
    path = SCRIPTS / name
    spec = importlib.util.spec_from_file_location(f"lite_smoke_{name.replace('-', '_')}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "script",
    [
        "atm-bd-task-assign-hook.py",
        "atm-bd-task-start-hook.py",
        "atm-bd-task-hook.py",
    ],
)
def test_hooks_run_in_process_with_controlled_ports(script: str) -> None:
    module = load_script(script)
    reply = module.hook(FakeRequest(), FakeStore(), FakePhaseFiles())
    assert isinstance(reply, HookReply)
    assert "not-applicable" in reply.to_json(None)


def test_cron_decider_imports_with_the_local_types_crate() -> None:
    assert callable(load_script("atm-bd-cron.py").decide)
