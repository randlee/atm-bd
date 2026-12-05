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


def load_installed_cron(repo: Path):
    script = repo / ".claude/skills/atm-bd-lite/scripts/atm-bd-cron-impl.py"
    spec = importlib.util.spec_from_file_location("lite_e2e_cron", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(script.parent))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(script.parent))
    return module


def tick(cron, phase: ScratchPhase, repo: Path) -> list[tuple[str, str]]:
    """Run one cron pass and apply its assignments as ATM would."""
    from types import SimpleNamespace

    from atm_bd_types import Status

    def show(bead_id):
        fields = dict(vars(phase.beads[bead_id]))
        fields["open_blockers"] = tuple(
            blocker
            for blocker in fields["open_blockers"]
            if phase.beads[blocker].status != Status.CLOSED
        )
        return SimpleNamespace(**fields, phase="root")

    store = SimpleNamespace(show=show)
    cron._assignment_store = lambda _cache, _phase: store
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


def test_real_atm_registers_and_disables_the_installed_hooks(tmp_path: Path) -> None:
    """Live daemon, unique phase, hooks only.

    No cron is scheduled, so nothing can tick and no assertion depends on the
    clock. Live `start`/`stop` with its cron waits for a controlled tick (#2647).
    """
    team = real_atm_team()
    name = f"e2e-{uuid.uuid4().hex[:12]}"
    repo = scratch_repo(tmp_path, FIXTURE.read_text(encoding="utf-8"), PHASE)
    modules = {
        "task.assign": "atm-bd-task-assign-hook",
        "task.start": "atm-bd-task-start-hook",
        "task.close": "atm-bd-task-hook",
    }

    def active() -> dict[str, bool]:
        rows = atm._rows("hook", name, team, repo)
        assert isinstance(rows, list), rows.message()
        return {row["hook"]: row["active"] for row in rows}

    try:
        for hook, module in modules.items():
            refusal = atm.register_hook(
                team, name, hook, module, repo, profile_package="atm_bd_lite"
            )
            assert refusal is None, refusal.message()
        assert active() == dict.fromkeys(HOOKS, True)
    finally:
        refusal = atm.disable_phase(team, name, repo)
    assert refusal is None, refusal.message()
    assert active() == dict.fromkeys(HOOKS, False)


def test_all_installed_modules_answer_atm_doctor_contract(
    stub_atm: Path, tmp_path: Path, monkeypatch
) -> None:
    """ATM 1.7.1 sends the same doctor envelope to all four registered modules."""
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
        "atm-bd-cron.py",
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
