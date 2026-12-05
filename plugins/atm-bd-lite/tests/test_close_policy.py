"""The lite layer evidence validator checks format only."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

from atm_bd_types import ErrorId, Hook

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "atm-bd-task-hook-impl.py"
HEAD = "0123456789abcdef0123456789abcdef01234567"


def load_profile():
    spec = importlib.util.spec_from_file_location("lite_close_policy", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.LiteProfile()


def test_valid_layer_block_passes_without_comparing_ledger_values() -> None:
    req = SimpleNamespace(
        close_report=f'done\n```json\n{{"layer":2,"base":"feature/x","head":"{HEAD}"}}\n```'
    )
    bead = SimpleNamespace(branch="feature/work")
    assert load_profile().verify_dev_evidence(req, bead) is None


def test_missing_multiple_malformed_and_extra_key_layer_blocks_refuse() -> None:
    profile = load_profile()
    bead = SimpleNamespace(branch="feature/work")
    reports = [
        "no layer evidence",
        (
            f'```json\n{{"layer":1,"base":"main","head":"{HEAD}"}}\n```\n'
            f'```json\n{{"layer":2,"base":"main","head":"{HEAD}"}}\n```'
        ),
        f'```json\n{{"layer":0,"base":"main","head":"{HEAD}"}}\n```',
        f'```json\n{{"layer":1,"base":"main","head":"{HEAD}","extra":true}}\n```',
        '```json\n{"layer":1,"base":"main","head":"ABC"}\n```',
    ]
    for report in reports:
        refusal = profile.verify_dev_evidence(
            SimpleNamespace(close_report=report), bead
        )
        assert refusal is not None
        assert refusal.id == ErrorId.STACK_NOT_RECORDED
        assert "feature/work" in refusal.message(Hook.TASK_CLOSE)
