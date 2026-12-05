"""Lite end to end on a scratch phase: install -> plan -> start -> cron assigns ->
task close -> wave review -> land -> stop (bead abd-ye4).

`install`, `start` and `stop` run the installed `atm-bd` console script, so run
this against a non-editable install (`uv sync --no-editable`, as CI does).
atm-bd has no `plan` command; the planned beads are `ScratchPhase`.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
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
    install_stub_bd,
)

FIXTURE = Path(__file__).with_name("fixtures") / "phase-lite.toml"
ATM_BD = Path(sys.executable).with_name("atm-bd")
HOOKS = ["task.assign", "task.start", "task.close"]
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
    install_stub_bd(directory)
    monkeypatch.setenv("PATH", f"{directory}{os.pathsep}{os.environ['PATH']}")
    # No path help: the installed command must find the installed lite scripts.
    monkeypatch.delenv("PYTHONPATH", raising=False)
    return directory


def atm_bd(repo: Path, *args: str) -> None:
    result = subprocess.run(
        [str(ATM_BD), *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr


def scratch_repo(root: Path, phase_file: str, name: str) -> Path:
    """Install lite into an empty repo and write its phase file."""
    repo = root / "repo"
    repo.mkdir()
    atm_bd(repo, "install", "atm-bd-lite", "--repo", str(repo))
    (repo / ".atm-bd" / f"phase-{name}.toml").write_text(phase_file, encoding="utf-8")
    return repo


def load_installed_cron(repo: Path):
    script = repo / ".claude/skills/atm-bd-lite/scripts/atm-bd-cron.py"
    spec = importlib.util.spec_from_file_location("lite_e2e_cron", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def tick(cron, phase: ScratchPhase, repo: Path) -> list[tuple[str, str]]:
    """Run one cron pass and apply its assignments as ATM would."""
    actions = cron.decide(facts(phase, repo), PARAMS, lambda _phase: phase)
    assert all(isinstance(action, Assign) for action in actions), actions
    for action in actions:
        phase.assigned(action.bead_id, action.to)
    return [(action.bead_id, action.to) for action in actions]


def stub_rows(stub: Path) -> dict[str, list[dict]]:
    return json.loads((stub / "atm-state.json").read_text(encoding="utf-8"))


def test_install_start_assign_close_review_land_stop(
    stub_atm: Path, tmp_path: Path
) -> None:
    repo = scratch_repo(tmp_path, FIXTURE.read_text(encoding="utf-8"), PHASE)
    scripts = (repo / ".claude/skills/atm-bd-lite/scripts").resolve()

    atm_bd(repo, "start", "--phase", PHASE)
    rows = stub_rows(stub_atm)
    assert [row["hook"] for row in rows["hook"]] == HOOKS
    assert [row["name"] for row in rows["cron"]] == [PHASE]
    registered = rows["hook"] + rows["cron"]
    assert all(row["active"] and row["team"] == TEAM for row in registered)
    assert all(Path(row["module_path"]).parent == scripts for row in registered)

    cron, phase = load_installed_cron(repo), ScratchPhase()
    assert tick(cron, phase, repo) == [("dev-1", "dev")]
    assert tick(cron, phase, repo) == []
    phase.complete("dev-1")
    assert tick(cron, phase, repo) == [("qa-1", "qa")]
    phase.complete("qa-1")
    assert tick(cron, phase, repo) == [("land-1", "lead")]
    phase.complete("land-1")
    assert tick(cron, phase, repo) == []

    atm_bd(repo, "stop", "--phase", PHASE)
    rows = stub_rows(stub_atm)
    assert not any(row["active"] for row in rows["hook"] + rows["cron"])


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


def test_real_atm_start_and_stop_register_and_remove_the_phase(
    tmp_path: Path, monkeypatch
) -> None:
    """Live daemon, unique phase, yearly schedule so that no tick fires."""
    team = real_atm_team()
    name = f"e2e-{uuid.uuid4().hex[:12]}"
    phase_file = (
        FIXTURE.read_text(encoding="utf-8")
        .replace('phase = "lite"', f'phase = "{name}"')
        .replace('team = "test-team"', f'team = "{team}"')
        .replace('"0 * * * * *"', '"@yearly"')
    )
    stub = tmp_path / "bin"
    stub.mkdir()
    install_stub_bd(stub)
    monkeypatch.setenv("PATH", f"{stub}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.delenv("PYTHONPATH", raising=False)
    repo = scratch_repo(tmp_path, phase_file, name)

    def active(kind: str) -> list[bool]:
        rows = atm._rows(kind, name, team, repo)
        assert isinstance(rows, list), rows.message()
        return [row["active"] for row in rows]

    try:
        atm_bd(repo, "start", "--phase", name)
        assert active("hook") == [True] * len(HOOKS)
        assert active("cron") == [True]
    finally:
        atm_bd(repo, "stop", "--phase", name)
    assert not any(active("hook") + active("cron"))
