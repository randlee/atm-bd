"""Lite end to end on a scratch phase: install -> plan -> start -> cron assigns ->
task close -> wave review -> land -> stop (bead abd-ye4).

Skeleton: skipped steps name the bead whose merge they wait for.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import uuid
from pathlib import Path

import pytest
from atm_bd import atm
from atm_bd_types import Assign, Params
from packaging.version import Version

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


def test_stub_atm_registrations_are_active_only_until_disabled(
    stub_atm: Path, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(atm, "_module_path", lambda _module: tmp_path / "module.py")
    assert atm.register_hook(TEAM, PHASE, "task.close", "lite.close", tmp_path) is None
    assert (
        atm.start_cron(TEAM, PHASE, PHASE, "0 * * * * *", "lite.cron", "stop", tmp_path)
        is None
    )

    def active() -> list[bool]:
        return [
            row["active"]
            for kind in ("hook", "cron")
            for row in atm._rows(kind, PHASE, TEAM, tmp_path)
        ]

    assert active() == [True, True]
    assert atm.disable_phase(TEAM, PHASE, tmp_path) is None
    assert active() == [False, False]


REAL_ATM_MINIMUM = Version("1.7.1")


def real_atm_team() -> str:
    """Return the caller's team, or skip saying why a real-atm run is not possible."""
    if shutil.which("atm") is None:
        pytest.skip("real-atm run: no `atm` on PATH")
    output = subprocess.run(
        ["atm", "--version"], capture_output=True, text=True, check=True, timeout=30
    ).stdout
    installed = Version(output.split()[-1])
    if installed < REAL_ATM_MINIMUM:
        pytest.skip(f"real-atm run: needs atm >= {REAL_ATM_MINIMUM}, found {installed}")
    team = os.environ.get("ATM_TEAM")
    if not team:
        pytest.skip("real-atm run: ATM_TEAM is not set")
    return team


def test_real_atm_accepts_and_removes_phase_registrations(
    tmp_path: Path, monkeypatch
) -> None:
    """Registers on the live daemon under a unique phase; the schedule is yearly."""
    team = real_atm_team()
    phase = f"e2e-{uuid.uuid4().hex[:12]}"
    module = tmp_path / "e2e_noop.py"
    module.write_text("TIMEOUT_MS = 2500\n", encoding="utf-8")
    monkeypatch.setattr(atm, "_module_path", lambda _module: module)

    def active(kind: str) -> list[bool]:
        rows = atm._rows(kind, phase, team, tmp_path)
        assert isinstance(rows, list), rows.message()
        return [row["active"] for row in rows]

    try:
        assert atm.register_hook(team, phase, "task.close", "noop", tmp_path) is None
        assert (
            atm.start_cron(team, phase, phase, "@yearly", "noop", "stop", tmp_path)
            is None
        )
        assert active("hook") == [True]
        assert active("cron") == [True]
    finally:
        refusal = atm.disable_phase(team, phase, tmp_path)
    assert refusal is None
    assert not any(active("hook") + active("cron"))
