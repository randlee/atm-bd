"""Lite task assign/start hooks on real beads.

Needs `ATM_TEST_BD` (CI's pinned bd) and `bd_cache_rs`; skips without them.
Nothing waits: every hook call and cron pass is run once, directly.
"""

from __future__ import annotations

import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from atm_bd import refresh

from .e2e_fixtures import PHASE, TEAM, install_stub_atm
from .test_e2e_scratch_phase import (
    FIXTURE,
    scratch_repo,
)

REAL_BD_SYNC_TIMEOUT_SECONDS = 120


def sync_real_cache(cache) -> None:
    """Use an ample test deadline and reject deferred snapshots explicitly."""
    assert refresh(cache, PHASE, REAL_BD_SYNC_TIMEOUT_SECONDS) is True


class Phase:
    """A scratch repo with lite installed and a small real bead graph."""

    def __init__(self, root: Path, phase_file: str | None = None) -> None:
        self.repo = scratch_repo(
            root,
            phase_file or FIXTURE.read_text(encoding="utf-8") + '\nroot = "tst-root"\n',
            PHASE,
        )
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True, timeout=60)
        self.bd("init", "--prefix", "tst", "--non-interactive", "--quiet")
        self.create("tst-root", "phase lite", "epic", "other")
        self.create("tst-s1", "sprint 1", "epic", "other", parent="tst-root")
        self.create("tst-dev", "dev task", "task", "dev", assignee="dev", parent="tst-s1")

    def bd(self, *args: str) -> str:
        result = subprocess.run(
            ["bd", *args],
            cwd=self.repo,
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
            stdin=subprocess.DEVNULL,
        )
        assert result.returncode == 0, result.stderr or result.stdout
        return result.stdout

    def create(
        self, bead_id, title, kind, stage, assignee=None, parent=None, **metadata
    ) -> None:
        labels = f"phase-{PHASE},stage:{stage}"
        args = ["create", title, "--id", bead_id, "--type", kind, "--labels", labels]
        if assignee:
            args += ["--assignee", assignee]
        if metadata:
            args += ["--metadata", json.dumps(metadata)]
        self.bd(*args, "--quiet")
        if parent:
            self.bd("update", bead_id, "--parent", parent)

@pytest.fixture
def real_bd(tmp_path: Path, monkeypatch) -> None:
    binary = os.environ.get("ATM_TEST_BD")
    if not binary:
        pytest.skip("real-bd run: ATM_TEST_BD (the pinned bd) is not set")
    pytest.importorskip("bd_cache_rs", reason="real-bd run: bd_cache_rs not installed")
    directory = install_stub_atm(tmp_path / "bin")
    (directory / "bd").symlink_to(Path(binary).resolve())
    monkeypatch.setenv("PATH", f"{directory}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("ATM_TEAM", TEAM)
    monkeypatch.setenv("ATM_IDENTITY", "lead")
    monkeypatch.setenv(
        "ATM_BD_CRON_SYNC_TIMEOUT_SECONDS", str(REAL_BD_SYNC_TIMEOUT_SECONDS)
    )
    monkeypatch.delenv("PYTHONPATH", raising=False)


def test_installed_assign_and_start_hooks_accept(
    real_bd: None, tmp_path: Path, monkeypatch
) -> None:
    phase = Phase(tmp_path)
    monkeypatch.chdir(phase.repo)
    phase.create("tst-candidate", "candidate", "task", "dev", parent="tst-s1")
    cache = importlib.import_module("bd_cache_rs").Cache(
        str(phase.repo), scopes=[PHASE], bd_binary=os.environ["ATM_TEST_BD"]
    )
    try:
        sync_real_cache(cache)
    finally:
        cache.close()

    def run_hook(hook: str, caller: str, target: str | None) -> dict:
        request = {
            "schema_version": "1.0.0",
            "hook": hook,
            "team": TEAM,
            "phase": PHASE,
            "caller": {"identity": caller, "team": TEAM, "host": None},
            "custom": {},
            "request": {
                "home_dir": str(phase.repo),
                "current_dir": str(phase.repo),
                "caller_identity": caller,
                "caller_team": TEAM,
                "to": {"agent": target} if target else None,
                "message_source": {"Inline": ""},
                "requires_ack": False,
                "task_id": "tst-candidate",
                "task_op": None,
                "dry_run": False,
            },
        }
        scripts = phase.repo / ".claude/skills/atm-bd-lite/scripts"
        script = scripts / f"atm-bd-task-{hook.split('.')[1]}-hook.py"
        result = subprocess.run(
            [sys.executable, str(script)],
            cwd=phase.repo,
            input=json.dumps(request),
            capture_output=True,
            text=True,
            check=True,
            timeout=120,
        )
        return json.loads(result.stdout)

    assigned = run_hook("task.assign", "lead", "dev")
    assert assigned["result"] == "pass-through", assigned

    row = json.loads(phase.bd("show", "tst-candidate", "--json"))[0]
    assert not row.get("assignee")
    started = run_hook("task.start", "dev", None)
    assert started["result"] == "pass-through", started
@pytest.mark.parametrize("closed", [True, False])
def test_superseded_start_is_resolved_only_if_bead_closed(
    real_bd: None, tmp_path: Path, monkeypatch, closed: bool
) -> None:
    from atm_bd.store.cache import CacheStore

    phase = Phase(tmp_path)
    monkeypatch.chdir(phase.repo)
    cache = importlib.import_module("bd_cache_rs").Cache(
        str(phase.repo), scopes=[PHASE], bd_binary=os.environ["ATM_TEST_BD"]
    )
    try:
        sync_real_cache(cache)
        result = cache.write(
            "tst-dev",
            "update",
            {"status": "in_progress"},
            {"status": "open", "assignee": "dev"},
            "test-start",
            "dev",
        )
        if closed:
            phase.bd("--actor", "dev", "close", "tst-dev", "--reason", "done")
        else:
            phase.bd("update", "tst-dev", "--assignee", "someone-else")
        escalations = CacheStore(cache, PHASE).drain()
        entry = cache.entry(result["seq"])
        bead = json.loads(phase.bd("show", "tst-dev", "--json"))[0]
        if closed:
            assert escalations == []
            assert entry["state"] == "resolved"
            assert "start superseded by closed bead" in entry["last_error"]
            assert bead["status"] == "closed"
        else:
            assert [item["seq"] for item in escalations] == [result["seq"]]
            assert entry["state"] == "escalated"
            assert bead["status"] == "open"
    finally:
        cache.close()
