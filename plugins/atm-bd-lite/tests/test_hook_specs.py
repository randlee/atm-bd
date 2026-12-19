"""Check each lite hook spec against its production handler with controlled inputs."""

import json
from pathlib import Path

import pytest
import yaml
from atm_bd import hook_check
from atm_bd_lite.hook_adapter import adapters

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "name", ["task-start.yaml", "task-assign.yaml", "task-close.yaml", "cron.yaml"]
)
def test_lite_hook_specs_match_real_handlers(name):
    spec = yaml.safe_load((ROOT / "diagrams" / name).read_text())
    checks = hook_check.check(spec, adapters(ROOT)[f"diagrams/{name}"])
    assert all(item["ok"] for item in checks), json.dumps(
        [item for item in checks if not item["ok"]], indent=2
    )
