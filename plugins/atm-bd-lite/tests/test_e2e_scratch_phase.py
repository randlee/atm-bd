"""Lite end to end on a scratch phase: install -> start -> hooks -> stop.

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

import atm_bd_lite
import pytest
from atm_bd import atm
from packaging.version import Version

from .e2e_fixtures import (
    PHASE,
    TEAM,
    install_stub_atm,
    install_stub_bd,
)

FIXTURE = Path(__file__).with_name("fixtures") / "phase-lite.toml"
ATM_BD = Path(sys.executable).with_name("atm-bd")
HOOKS = ["task.assign", "task.start", "task.close"]


@pytest.fixture
def stub_atm(tmp_path: Path, monkeypatch) -> Path:
    directory = install_stub_atm(tmp_path / "bin")
    install_stub_bd(directory)
    monkeypatch.setenv("ATM_IDENTITY", "lead")
    monkeypatch.setenv("PATH", f"{directory}{os.pathsep}{os.environ['PATH']}")
    # No path help: the installed command must find the installed lite scripts.
    monkeypatch.delenv("PYTHONPATH", raising=False)
    return directory


def atm_bd(repo: Path, *args: str, env: dict[str, str] | None = None) -> None:
    result = subprocess.run(
        [str(ATM_BD), *args],
        cwd=repo,
        env=env,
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
    (repo / ".atm-bd").mkdir()
    (repo / ".atm-bd" / f"phase-{name}.toml").write_text(phase_file, encoding="utf-8")
    # Registration tests use a controlled cache preflight when the optional
    # native wheel is absent; real-cache tests install the real dependency.
    env = os.environ.copy()
    if importlib.util.find_spec("bd_cache_rs") is None:
        cache_stub = root / "cache-preflight-stub"
        cache_stub.mkdir()
        (cache_stub / "bd_cache_rs.py").write_text(
            '__version__ = "0.2.0"\n', encoding="utf-8"
        )
        env["PYTHONPATH"] = str(cache_stub)
    atm_bd(repo, "install", "atm-bd-lite", "--repo", str(repo), env=env)
    return repo


def stub_rows(stub: Path) -> dict[str, list[dict]]:
    return json.loads((stub / "atm-state.json").read_text(encoding="utf-8"))


def test_install_start_and_stop_register_only_hooks(
    stub_atm: Path, tmp_path: Path
) -> None:
    repo = scratch_repo(tmp_path, FIXTURE.read_text(encoding="utf-8"), PHASE)
    scripts = (repo / ".claude/skills/atm-bd-lite/scripts").resolve()

    atm_bd(repo, "start", "--phase", PHASE)
    rows = stub_rows(stub_atm)
    assert [row["hook"] for row in rows["hook"]] == HOOKS
    assert rows["cron"] == []
    registered = rows["hook"]
    assert all(row["active"] and row["team"] == TEAM for row in registered)
    assert all(Path(row["module_path"]).parent == scripts for row in registered)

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


def test_real_atm_registers_and_disables_the_installed_hooks(tmp_path: Path) -> None:
    """Live daemon, unique phase, hooks only.

    No cron is part of the Lite profile; this checks only live hook registration.
    """
    team = real_atm_team()
    name = f"e2e-{uuid.uuid4().hex[:12]}"
    repo = scratch_repo(tmp_path, FIXTURE.read_text(encoding="utf-8"), PHASE)
    scripts = repo / ".claude/skills/atm-bd-lite/scripts"

    def active() -> dict[str, bool]:
        rows = atm._rows("hook", name, team, repo)
        assert isinstance(rows, list), rows.message()
        return {row["hook"]: row["active"] for row in rows}

    try:
        commands = [
            atm.hook_command(hook, scripts / script, name, repo)
            for hook, script in atm_bd_lite.HOOK_SCRIPTS.items()
        ]
        refusal = atm.run_commands(commands, team, name, repo)
        assert refusal is None, refusal.message()
        assert active() == dict.fromkeys(HOOKS, True)
    finally:
        refusal = atm.disable_phase(team, name, repo)
    assert refusal is None, refusal.message()
    assert active() == dict.fromkeys(HOOKS, False)


def test_all_installed_modules_answer_atm_doctor_contract(
    stub_atm: Path, tmp_path: Path, monkeypatch
) -> None:
    """ATM 1.7.1 sends the same doctor envelope to each registered hook."""
    import os
    import subprocess
    import sys

    repo = scratch_repo(tmp_path, FIXTURE.read_text(encoding="utf-8"), PHASE)
    scripts = repo / ".claude/skills/atm-bd-lite/scripts"
    request = '{"schema_version":"1.1.0","hook":"doctor","team":"atm-dev","phase":"lite","custom":{"goal":"ship"}}'
    env = {
        key: value
        for key, value in os.environ.items()
        if key in {"PATH", "HOME", "ATM_TEAM", "ATM_PHASE"}
    }
    monkeypatch.chdir(repo)
    for name in (
        "atm-bd-task-assign-hook.py",
        "atm-bd-task-start-hook.py",
        "atm-bd-task-hook.py",
    ):
        result = subprocess.run(
            [sys.executable, str(scripts / name), "doctor"],
            input=request,
            text=True,
            capture_output=True,
            cwd=repo,
            env=env,
            check=True,
            timeout=30,
        )
        assert json.loads(result.stdout) == {
            "success": True,
            "message": "ok",
            "findings": [],
        }
