"""Deterministic stdin/reply smokes for the moved hook entry points."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "plugins/atm-bd-lite/scripts"


@pytest.mark.parametrize(
    "script",
    [
        "atm-bd-task-assign-hook.py",
        "atm-bd-task-start-hook.py",
        "atm-bd-task-hook.py",
    ],
)
def test_hook_stdin_request_returns_typed_reply(script: str) -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / script)],
        input="{}\n",
        text=True,
        capture_output=True,
        check=True,
        timeout=5,
    )

    reply = json.loads(result.stdout)
    assert reply["result"] == "refused"
    assert "REQUEST_INVALID" in reply["message"]
    assert result.stderr == ""


def test_cron_decider_imports_with_the_local_types_crate() -> None:
    path = SCRIPTS / "atm-bd-cron.py"
    spec = importlib.util.spec_from_file_location("atm_bd_lite_cron", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert callable(module.decide)
