"""Level 3/4: the real command.run and `atm-bd queues` against a stub `bd` and `atm` first on PATH.

Outcomes only (reply, named failure and fix, cache file written or unchanged, no stub process left), never elapsed
time. A hang is a stub blocked opening a named pipe nobody writes, so it ends only when command.run kills it.
"""

from __future__ import annotations

import argparse
import json
import os
import select
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest
from atm_bd.orchestration import queues

WIDTH = max(len(label) for _, label, _ in queues.QUEUES)

REPO = Path(__file__).resolve().parents[2]
BIN = Path(__file__).resolve().parent / "support" / "bin"
FIXTURES = REPO / "tests" / "fixtures" / "bd-stub"
SEED = "2026-12-20T00:00:00+00:00"
NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
DOLT_DROP = 'failed to check if database "sc-compose" exists on server 127.0.0.1:3308: invalid connection'


def gone(pid: int) -> bool:
    """Wait for the process to exit, by an exit event (pidfd on Linux, kqueue on macOS), never a sleep."""
    try:
        if pidfd_open := getattr(os, "pidfd_open", None):
            fd = pidfd_open(pid)
            try:
                return bool(select.select([fd], [], [], 30)[0])
            finally:
                os.close(fd)
        queue = select.kqueue()
        event = select.kevent(pid, select.KQ_FILTER_PROC, select.KQ_EV_ADD | select.KQ_EV_ONESHOT, select.KQ_NOTE_EXIT)
        return bool(queue.control([event], 1, 30))
    except ProcessLookupError:
        return True


@pytest.fixture
def stub(tmp_path, monkeypatch):
    """A repo with phases l (recorded root present, closed) and m (recorded root missing), a git repo with origin
    refs and no GitHub origin, whose bd and atm are the stubs; returns (repo, set modes). Phase l by default."""
    repo = tmp_path / "repo"
    (repo / ".atm-bd").mkdir(parents=True)
    for x in "lm":
        (repo / ".atm-bd" / f"phase-{x}.toml").write_text(
            f'root = "abd-phase-{x}"\nplan = "p.jsonl"\nphase-lead = "lead"\nteam = "team"\n'
            f'integration_branch = "integrate/phase-{x}"\nbase_branch = "origin/develop"\n'
        )
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
    subprocess.run([*git, "init", "-q", "-b", "develop"], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "base"], check=True)
    for ref in (
        "refs/remotes/origin/develop",
        "refs/remotes/origin/integrate/phase-l",
        "refs/remotes/origin/integrate/phase-m",
    ):
        subprocess.run([*git, "update-ref", ref, "HEAD"], check=True)
    pipe, pids = tmp_path / "never-written", tmp_path / "pids"
    os.mkfifo(pipe)
    pids.touch()
    monkeypatch.setenv("PATH", f"{BIN}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("BD_STUB_PIPE", str(pipe))
    monkeypatch.setenv("BD_STUB_PIDS", str(pids))
    monkeypatch.setenv("BD_STUB_FIXTURE", str(FIXTURES / "phase-l.json"))
    for name in ("BD_STUB_LIST", "BD_STUB_READY", "BD_STUB_SHOW", "ATM_STUB"):
        monkeypatch.delenv(name, raising=False)

    def modes(**values: str) -> list[int]:
        for key, value in values.items():
            if key == "phase":
                monkeypatch.setenv("BD_STUB_FIXTURE", str(FIXTURES / f"phase-{value}.json"))
                continue
            monkeypatch.setenv(key.upper() if key == "atm_stub" else f"BD_STUB_{key.upper()}", value)
        return [int(line) for line in pids.read_text().split()]

    yield repo, modes
    assert all(gone(pid) for pid in modes()), "a stub bd process outlived its call"


def cache_file(repo: Path, phase: str = "l") -> Path:
    return repo / ".atm-bd" / "bead-queues" / f"abd-phase-{phase}.beads.json"


def seed(repo: Path, phase: str = "l") -> bytes:
    rows = json.loads(json.loads((FIXTURES / f"phase-{phase}.json").read_text())["list"]["stdout"])
    cache_file(repo, phase).parent.mkdir(parents=True, exist_ok=True)
    cache_file(repo, phase).write_text(json.dumps({"rows": rows, "read_at": SEED}))
    return cache_file(repo, phase).read_bytes()


def run_queues(repo: Path, capsys, timeout: int = 2, phase: str = "l") -> tuple[int, str]:
    args = argparse.Namespace(
        phase=phase, root=None, stack=False, all=False, timeout=timeout, json=False, min_age=10, state_file=None
    )
    code = queues.main(args, repo_root=repo, now=NOW)
    return code, capsys.readouterr().out


# bd collector docstring table (REQ-ABD-0090 queues): every list/ready outcome, cache present or absent.
@pytest.mark.parametrize("cache", ["present", "absent"])
@pytest.mark.parametrize("ready", ["ok", "hang"])
@pytest.mark.parametrize("listed", ["ok", "hang"])
def test_queues_table_through_real_runner(stub, capsys, listed, ready, cache):
    repo, modes = stub
    modes(list=listed, ready=ready)
    before = seed(repo) if cache == "present" else None
    code, out = run_queues(repo, capsys)
    assert code == (queues.PARTIAL if "hang" in (listed, ready) else queues.COMPLETE)
    assert out.startswith("Bead queues · descendants of abd-phase-l")
    # The root row, fresh, cached, or from bd show when neither exists.
    assert "phase l is closed (closed 2026-12-20T12:53:03Z)" in out
    if listed == "ok":
        assert json.loads(cache_file(repo).read_text())["read_at"] != SEED  # written whole after the fresh list
    elif cache == "present":
        assert cache_file(repo).read_bytes() == before  # unchanged
    else:
        assert not cache_file(repo).exists()
    rows = listed == "ok" or cache == "present"
    assert (f"STALE: rows as of {SEED}" in out) == (listed == "hang" and cache == "present")
    assert ("ready: computed (bd ready timed out)" in out) == (ready == "hang" and rows)
    if not rows:  # no rows: bead-state queues show `?`, ATM queues still count
        assert f"{'Dev ready -> needs dispatch':{WIDTH}}     ?" in out
        assert f"{'In flight (ATM task open)':{WIDTH}}     0" in out
    if "hang" in (listed, ready):
        assert "bd did not answer within " in out and "s: check the dolt server (bd doctor) and host load" in out
    else:
        assert "Dev ready -> needs dispatch" in out and "    0  lead -> dev" in out


# #609, Rand: "the 'atm-bd queues' is required to always return an actionable result. if bd timeout occurs, the
# known results must be shown and a reasonable message displayed."
@pytest.mark.parametrize("cache", ["present", "absent"])
def test_dolt_drop_shows_known_results_with_cause_and_next_step(stub, capsys, cache):
    repo, modes = stub
    modes(list="dolt-drop")
    if cache == "present":
        seed(repo)
    code, out = run_queues(repo, capsys)
    assert code == queues.PARTIAL
    assert DOLT_DROP in out and "bd failed: retry; if it repeats run bd doctor" in out  # the cause and one next step
    assert "host" in out.lower()  # the agent host line
    assert "In flight (ATM task open)" in out  # ATM section
    assert out.count("stack:") == 1 and "git unavailable" not in out  # git section read
    assert ("STALE: rows as of" in out) == (cache == "present")


@pytest.mark.parametrize("mode", ["hang-with-child", "error", "garbage"])
def test_list_failure_modes_name_the_failure(stub, capsys, mode):
    # command.run: a grandchild holding the pipe outlives a plain kill, so the whole group is killed.
    repo, modes = stub
    modes(list=mode)
    code, out = run_queues(repo, capsys)
    assert code == queues.PARTIAL and "! bd: bd --readonly list" in out


# Rand 2026-12-20: phase m has no root bead (recorded: bd show answers "ambiguous issue ID"): exit 2 with the fix.
@pytest.mark.parametrize("listed", ["ok", "hang"])
def test_missing_root_is_named_with_its_fix(stub, capsys, listed):
    repo, modes = stub
    modes(phase="m", list=listed)
    code, out = run_queues(repo, capsys, phase="m")
    assert code == queues.FAILED
    assert "phase m has no root bead abd-phase-m: pour it, or restore it if it was removed" in out


def test_root_not_determined_in_time_shows_known_sections_and_exits_3(stub, capsys):
    # Cache file present and list hung: show never runs, the cached rows lack the root.
    repo, modes = stub
    modes(phase="m", list="hang")
    seed(repo, "m")
    code, out = run_queues(repo, capsys, phase="m")
    assert code == queues.PARTIAL
    assert "if it was never poured, pour it; if it lacks the label, run `bd update abd-phase-m" in out
    assert "In flight (ATM task open)" in out and out.count("stack:") == 1


def test_show_hang_without_cache_does_not_hide_a_root_in_the_rows(stub, capsys):
    repo, modes = stub
    modes(show="hang")
    code, out = run_queues(repo, capsys)
    assert code == queues.COMPLETE and "root abd-phase-l" not in out


def test_atm_refused_keeps_bead_queues(stub, capsys):
    repo, modes = stub
    modes(atm_stub="refused")
    code, out = run_queues(repo, capsys)
    assert code == queues.PARTIAL
    assert "! atm:" in out and "run atm doctor, then rerun" in out


def test_stub_is_first_on_path(stub):
    assert shutil.which("bd") == str(BIN / "bd")
