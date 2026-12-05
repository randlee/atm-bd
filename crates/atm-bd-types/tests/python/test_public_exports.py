from __future__ import annotations

from pathlib import Path

import atm_bd
from atm_bd_types import CheckState, StackFact, Stage, Status
from atm_bd_types._native import _bead, _layer, _stack, encode_evidence


def test_bead_helpers_are_exported_from_atm_bd_as_native_aliases() -> None:
    assert atm_bd.bead is _bead
    assert atm_bd.layer is _layer
    assert atm_bd.stack is _stack
    assert atm_bd.encode_evidence is encode_evidence


def test_collect_stack_is_available_from_public_package_and_collects_a_layer() -> None:
    item = atm_bd.bead(
        "stack-1",
        status=Status.OPEN,
        stage=Stage.STACK,
        stack=atm_bd.stack([atm_bd.layer("feature/x", "a" * 40, 7, "main")]),
    )

    class Config:
        def key(self, name: str) -> str | None:
            return "main" if name == "integration_branch" else None

    result = atm_bd.collect_stack([item], Config())
    assert result is not None
    assert result.stack.layers[-1].branch == "feature/x"
    assert result.trunk == "main"


def test_collect_checks_is_available_from_public_package_and_checks_the_top_layer(monkeypatch) -> None:
    from atm_bd import cron_collect

    stack_bead = atm_bd.bead(
        "stack-1",
        status=Status.OPEN,
        stage=Stage.STACK,
        stack=atm_bd.stack([atm_bd.layer("feature/x", "a" * 40, 7, "main")]),
    )

    class Config:
        def key(self, name: str) -> str | None:
            return "owner/repo" if name == "repo" else None

    facts = StackFact(
        stack_bead,
        atm_bd.stack([atm_bd.layer("feature/x", "a" * 40, 7, "main")]),
        "main",
        None,
    )
    monkeypatch.setattr(
        cron_collect, "_command", lambda args, repo: "a" * 40 if "headRefOid" in args else '["success"]'
    )

    result = atm_bd.collect_checks(Path("."), Config(), facts)
    assert result is not None
    assert result.head == "a" * 40
    assert result.state == CheckState.PASSING
