"""Lite phase on real beads: plan with `bd`, close through the installed
task.close hook, and drive the installed cron from the real cache.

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
from types import SimpleNamespace

import pytest
from atm_bd import refresh
from atm_bd_types import Assign, CheckState

from .e2e_fixtures import HEAD, PHASE, TEAM, _PhaseFile, install_stub_atm
from .test_e2e_scratch_phase import (
    FIXTURE,
    PARAMS,
    atm_bd,
    load_installed_cron,
    scratch_repo,
)

LAYER = {"layer": 1, "base": "main", "head": HEAD}
REAL_BD_SYNC_TIMEOUT_SECONDS = 120


def sync_real_cache(cache) -> None:
    """Use an ample test deadline and reject deferred snapshots explicitly."""
    assert refresh(cache, PHASE, REAL_BD_SYNC_TIMEOUT_SECONDS) is True


class Phase:
    """A scratch repo with lite installed, started, and planned in real beads."""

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
        self.create("tst-dev", "dev", "task", "dev", "dev", "tst-s1", branch="f/s1")
        self.create(
            "tst-qa", "qa", "task", "qa", "qa", "tst-s1", checked_bead="tst-dev"
        )
        self.create("tst-land", "land", "task", "land", "lead", "tst-root")
        self.bd("dep", "add", "tst-qa", "tst-dev", "--type", "blocks")
        self.bd("dep", "add", "tst-land", "tst-qa", "--type", "blocks")
        self.tasks: set[str] = set()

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

    def tick(self) -> list[tuple[str, str]]:
        """One pass of the installed cron over the real bead cache."""
        layer = SimpleNamespace(pr=1, branch="f/s1", head=HEAD)
        facts = SimpleNamespace(
            phase=PHASE,
            tasks=[],
            phase_file=_PhaseFile(str(self.repo), root="tst-root"),
            stack=SimpleNamespace(stack=SimpleNamespace(layers=[layer]), trunk="main"),
            top_checks=SimpleNamespace(head=HEAD, state=CheckState.PASSING),
        )
        # The cron host syncs the cache before the profile decides.
        cache = importlib.import_module("bd_cache_rs").Cache(
            str(self.repo), scopes=[PHASE], bd_binary=os.environ["ATM_TEST_BD"]
        )
        try:
            sync_real_cache(cache)
        finally:
            cache.close()
        actions = load_installed_cron(self.repo).decide(facts, PARAMS)
        assert all(isinstance(action, Assign) for action in actions), actions
        return [(action.bead_id, action.to) for action in actions]

    def close_hook(self, bead_id: str, caller: str, report: str) -> dict:
        """Run the installed task.close hook on the request ATM would send."""
        request = {
            "schema_version": "1.0.0",
            "hook": "task.close",
            "team": TEAM,
            "phase": PHASE,
            "caller": {"identity": caller, "team": TEAM, "host": None},
            "custom": {},
            "request": {
                "home_dir": str(self.repo),
                "current_dir": str(self.repo),
                "caller_identity": caller,
                "caller_team": TEAM,
                "to": None,
                "message_source": {"Inline": report},
                "requires_ack": False,
                "task_id": bead_id,
                "task_op": {"op": "close", "outcome": "completed"},
                "dry_run": False,
            },
        }
        script = self.repo / ".claude/skills/atm-bd-lite/scripts/atm-bd-task-hook.py"
        result = subprocess.run(
            [sys.executable, str(script)],
            cwd=self.repo,
            input=json.dumps(request),
            capture_output=True,
            text=True,
            check=True,
            timeout=120,
        )
        return json.loads(result.stdout)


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


def close_dev(phase: Phase) -> None:
    """Close the dev bead, then run the close hook and check it accepts."""
    phase.bd("--actor", "dev", "close", "tst-dev", "--reason", "done")
    # A dev close needs a fix block as well as the layer block today.
    report = "\n".join(
        f"```json\n{json.dumps(block)}\n```"
        for block in (LAYER, {"not_reproducible": "n/a"})
    )
    reply = phase.close_hook("tst-dev", "dev", report)
    assert reply["result"] == "handled", reply
    close, trigger = reply["atm-action"]
    assert close["command"] == "task.close"
    assert close["request"]["task_id"] == "tst-dev"
    assert trigger == {
        "command": "cron.trigger",
        "request": {"phase": PHASE, "delay_secs": 0},
    }


def test_plan_start_assign_and_dev_close_on_real_beads(
    real_bd: None, tmp_path: Path, monkeypatch
) -> None:
    phase = Phase(tmp_path)
    monkeypatch.chdir(phase.repo)
    atm_bd(phase.repo, "start", "--phase", PHASE)
    assert phase.tick() == [("tst-dev", "dev")]
    close_dev(phase)
    atm_bd(phase.repo, "stop", "--phase", PHASE)


def test_review_and_land_on_real_beads(
    real_bd: None, tmp_path: Path, monkeypatch
) -> None:
    phase = Phase(tmp_path)
    monkeypatch.chdir(phase.repo)
    assert phase.tick() == [("tst-dev", "dev")]
    close_dev(phase)

    assert phase.tick() == [("tst-qa", "qa")]
    # The lite close hook leaves QA and LAND to ATM: no cron.trigger from it.
    phase.bd("--actor", "qa", "close", "tst-qa", "--reason", "pass")
    assert phase.close_hook("tst-qa", "qa", "pass")["result"] == "not-applicable"

    assert phase.tick() == [("tst-land", "lead")]
    phase.bd("--actor", "lead", "close", "tst-s1", "--reason", "completed")
    phase.bd("--actor", "lead", "close", "tst-land", "--reason", "landed")
    assert phase.close_hook("tst-land", "lead", "ok")["result"] == "not-applicable"
    assert phase.tick() == []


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
    script = phase.repo / ".claude/skills/atm-bd-lite/scripts/atm-bd-cron.py"
    tick = subprocess.run(
        [sys.executable, str(script)],
        cwd=phase.repo,
        input=json.dumps(
            {"hook": "cron.tick", "phase": PHASE, "caller": {"identity": "lead"}}
        ),
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )
    reply = json.loads(tick.stdout)
    assert reply["result"] in ("pass-through", "handled"), reply
    row = json.loads(phase.bd("show", "tst-candidate", "--json"))[0]
    assert row["assignee"] == "dev" and row["status"] == "in_progress"


def _queue_test_conflict(phase: Phase) -> None:
    phase.create("tst-conflict", "conflict", "task", "other", "dev")
    cache = importlib.import_module("bd_cache_rs").Cache(
        str(phase.repo), scopes=[PHASE], bd_binary=os.environ["ATM_TEST_BD"]
    )
    try:
        sync_real_cache(cache)
        cache.write(
            "tst-conflict",
            "update",
            {"status": "in_progress"},
            {"status": "open", "assignee": "dev"},
            "test-conflict",
            "dev",
        )
        phase.bd("update", "tst-conflict", "--assignee", "other")
    finally:
        cache.close()


def _dispatch_test_cron(
    script: Path, repo: Path, state_file: Path, hook: str, apply: bool = True
) -> dict:
    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=repo,
        input=json.dumps(
            {"hook": hook, "phase": PHASE, "caller": {"identity": "lead"}}
        ),
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    reply = json.loads(result.stdout)
    if apply and reply.get("result") == "handled":
        state = json.loads(state_file.read_text())
        for action in reply["atm-action"]:
            assert action["command"] == "task.assign" and action["as"] == "lead"
            request = action["request"]
            state["tasks"].append(
                {
                    "task_id": request["task_id"],
                    "assignee": request["to"]["agent"],
                    "assigner": action["as"],
                    "state": "assigned",
                    "team": TEAM,
                }
            )
        state_file.write_text(json.dumps(state))
    return reply


def test_installed_cron_ticks_assign_real_dev_qa_land(
    real_bd: None, tmp_path: Path, monkeypatch
) -> None:
    """Real beads and cache; deterministic ATM/provider inputs; no scheduler waits."""
    phase_file = FIXTURE.read_text(encoding="utf-8") + (
        '\nroot = "tst-root"\nrepo = "owner/repo"\n'
    )
    phase = Phase(tmp_path, phase_file)
    monkeypatch.chdir(phase.repo)
    atm_bd(phase.repo, "start", "--phase", PHASE)
    (tmp_path / "bin" / "require-identity").touch()
    monkeypatch.delenv("ATM_IDENTITY", raising=False)
    phase.create(
        "tst-stack",
        "stack",
        "task",
        "stack",
        parent="tst-root",
        layers=[{"branch": "f/s1", "head": HEAD, "pr": 1, "base": "main"}],
    )
    bin_dir = tmp_path / "bin"
    gh = bin_dir / "gh"
    gh.write_text(
        f"#!{sys.executable}\nimport json,sys\n"
        f"merged = {json.dumps({'data': {'repository': {'p0': {'state': 'MERGED', 'headRefOid': HEAD, 'mergeCommit': {'oid': HEAD}}}}})!r}\n"
        f"print(merged if 'graphql' in sys.argv else ({HEAD!r} if '.headRefOid' in sys.argv else json.dumps(['SUCCESS'])))\n",
        encoding="utf-8",
    )
    gh.chmod(0o755)
    script = phase.repo / ".claude/skills/atm-bd-lite/scripts/atm-bd-cron.py"
    state_file = bin_dir / "atm-state.json"

    def cron(hook: str = "cron.tick", apply: bool = True) -> dict:
        return _dispatch_test_cron(script, phase.repo, state_file, hook, apply)

    def task_ids() -> list[str]:
        return [
            row["task_id"]
            for row in json.loads(state_file.read_text())["tasks"]
            if row["state"] == "assigned"
        ]

    def complete(task_id: str, actor: str) -> None:
        phase.bd("--actor", actor, "close", task_id, "--reason", "done")
        state = json.loads(state_file.read_text())
        for row in state["tasks"]:
            if row["task_id"] == task_id:
                row["state"] = "complete"
        state_file.write_text(json.dumps(state))

    _queue_test_conflict(phase)
    assert cron("cron.stop") == {"stop": False}
    reply = cron(apply=False)
    assert reply["result"] == "handled", reply
    assert len(reply["cron-output"]) == 1
    assert reply["cron-output"][0]["kind"] == "error"
    assert "BEAD_RACED" in reply["cron-output"][0]["body"]
    assert task_ids() == []
    assert (
        json.loads(phase.bd("show", "tst-dev", "--json"))[0]["metadata"]["phase_bead"]
        == "tst-root"
    )
    second = cron()
    assert second["result"] == "pass-through", second
    assert any(
        "Assignment for tst-dev" in item["body"] for item in second["cron-output"]
    )
    assert task_ids() == []
    third = cron()
    assert third["result"] == "handled", third
    assert task_ids() == ["tst-dev"]
    fourth = cron()
    assert fourth["result"] == "pass-through", fourth
    assert all(
        "BEAD_RACED" not in item["body"] for item in fourth.get("cron-output", [])
    )
    assert task_ids() == ["tst-dev"]
    complete("tst-dev", "dev")
    assert cron()["result"] == "handled"
    assert task_ids() == ["tst-qa"]
    complete("tst-qa", "qa")
    assert cron()["result"] == "handled"
    assert task_ids() == ["tst-land"]
    complete("tst-land", "lead")
    phase.bd("--actor", "lead", "close", "tst-stack", "--reason", "done")
    phase.bd("--actor", "lead", "close", "tst-root", "--reason", "done", "--force")
    assert cron()["result"] == "pass-through"
    assert cron("cron.stop")["stop"] is True


def test_landed_pass_closes_land_and_stack_on_real_beads(
    real_bd, tmp_path, monkeypatch
):
    from atm_bd.beads import Cache
    from atm_bd.store.cache import CacheStore
    from atm_bd_types import TaskFact, TaskState

    phase = Phase(tmp_path)
    monkeypatch.chdir(phase.repo)
    phase.create("tst-stack", "stack", "task", "stack", parent="tst-root")
    for bead_id in ("tst-dev", "tst-qa", "tst-s1"):
        phase.bd("close", bead_id, "--reason", "done", "--force")
    native = importlib.import_module("bd_cache_rs").Cache(
        str(phase.repo), scopes=[PHASE], bd_binary=os.environ["ATM_TEST_BD"]
    )
    try:
        sync_real_cache(native)
        cache = Cache(PHASE, native)
        rows = cache.list()
        assert isinstance(rows, list), rows
        cron_impl = load_installed_cron(phase.repo)
        landing = sys.modules[cron_impl.landed_pass.__module__]
        monkeypatch.setattr(landing, "_merged_layers", lambda *_: True)
        facts = SimpleNamespace(
            phase=PHASE,
            tasks=[TaskFact("tst-land", "lead", TaskState.COMPLETE, "tst-land")],
            stack=SimpleNamespace(
                bead=SimpleNamespace(id="tst-stack"),
                stack=SimpleNamespace(layers=[object()]),
            ),
            phase_file=_PhaseFile("owner/repo", root="tst-root"),
        )
        reports, written = landing.landed_pass(cache, rows, facts, set(), phase.repo)
        assert reports == []
        assert written == {"tst-land"}
        assert CacheStore(native, PHASE).drain() == []
        sync_real_cache(native)
        rows = cache.list()
        assert isinstance(rows, list), rows
        reports, written = landing.landed_pass(cache, rows, facts, set(), phase.repo)
        assert reports == [] and written == {"tst-stack"}
        assert CacheStore(native, PHASE).drain() == []
    finally:
        native.close()
    for bead_id in ("tst-land", "tst-stack"):
        row = json.loads(phase.bd("show", bead_id, "--json"))[0]
        assert row["status"] == "closed", row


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
