"""Lite end to end on a scratch phase: install -> plan -> start -> cron assigns ->
task close -> wave review -> land -> stop (bead abd-ye4).

Skeleton: skipped steps name the bead whose merge they wait for.
"""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import pytest
from atm_bd import atm
from atm_bd_types import Assign, Params

from .e2e_fixtures import (
    PHASE,
    TEAM,
    ScratchPhase,
    facts,
    install_stub_atm,
)

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "atm-bd-cron.py"
SPEC = importlib.util.spec_from_file_location("lite_e2e_cron", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
cron = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cron)

PARAMS = Params(
    [
        ("dev_template", "templates/dev.xml.j2"),
        ("qa_template", "templates/qa.xml.j2"),
        ("land_template", "templates/land.xml.j2"),
    ]
)


@pytest.fixture
def stub_atm(tmp_path: Path, monkeypatch) -> Path:
    directory = install_stub_atm(tmp_path / "bin")
    monkeypatch.setenv("PATH", f"{directory}{os.pathsep}{os.environ['PATH']}")
    return directory


def tick(phase: ScratchPhase, repo: Path) -> list[tuple[str, str]]:
    """Run one cron pass and apply its assignments as ATM would."""
    actions = cron.decide(facts(phase, repo), PARAMS, lambda _phase: phase)
    assert all(isinstance(action, Assign) for action in actions), actions
    for action in actions:
        phase.assigned(action.bead_id, action.to)
    return [(action.bead_id, action.to) for action in actions]


@pytest.mark.skip(reason="waits for abd-rf5: atm-bd install <plugin>")
def test_install_puts_lite_into_the_scratch_repo() -> None:
    raise NotImplementedError


@pytest.mark.skip(reason="waits for abd-h0t: atm-bd start/stop with the lite profile")
def test_start_registers_and_stop_removes_hooks_and_cron() -> None:
    raise NotImplementedError


def test_cron_assigns_dev_then_review_then_land(stub_atm: Path, tmp_path: Path) -> None:
    phase = ScratchPhase()

    assert tick(phase, tmp_path) == [("dev-1", "dev")]
    assert tick(phase, tmp_path) == []
    phase.complete("dev-1")
    assert tick(phase, tmp_path) == [("qa-1", "qa")]
    phase.complete("qa-1")
    assert tick(phase, tmp_path) == [("land-1", "lead")]
    phase.complete("land-1")
    assert tick(phase, tmp_path) == []


def test_stub_atm_registrations_are_active_only_until_disabled(stub_atm: Path, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(atm, "_module_path", lambda _module: tmp_path / "module.py")
    assert atm.register_hook(TEAM, PHASE, "task.close", "lite.close", tmp_path) is None
    assert atm.start_cron(TEAM, PHASE, PHASE, "0 * * * * *", "lite.cron", "stop", tmp_path) is None

    def active() -> list[bool]:
        return [row["active"] for kind in ("hook", "cron") for row in atm._rows(kind, PHASE, TEAM, tmp_path)]

    assert active() == [True, True]
    assert atm.disable_phase(TEAM, PHASE, tmp_path) is None
    assert active() == [False, False]
