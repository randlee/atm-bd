"""Ownership policy and hook adapters with deterministic controlled inputs."""
from __future__ import annotations

import io
import json
from types import SimpleNamespace

from atm_bd_types import ErrorId, Hook, HookReply, ReadFailure, Refusal, Stage, Status, _stores
from atm_bd_types._native import _bead, decide_ownership


class FakeStore:
    def __init__(self, beads):
        self.beads = beads
        self.reads: list[str] = []

    def show(self, bead_id):
        self.reads.append(bead_id)
        return self.beads.get(bead_id, Refusal(ErrorId.BEAD_NOT_FOUND, bead=bead_id))


class FakePhase:
    def __init__(self, profile, root):
        self.profile = profile
        self.root = root

    def key(self, name):
        return self.root if name == "root" else None


def test_pyo3_decide_ownership_returns_typed_variants_and_precedence() -> None:
    missing_chain = decide_ownership(None, "phase.toml", None, None, ["lite"], "task")
    assert missing_chain.not_applicable and not missing_chain.owned
    chain_required = decide_ownership(None, "phase.toml", "lite", "root", ["lite"], "task")
    assert chain_required.chain_required
    owned = decide_ownership(["task", "root"], "phase.toml", "lite", "root", ["lite"], "task")
    assert owned.owned and owned.failure is None
    foreign = decide_ownership(None, "phase.toml", "other", None, ["lite"], "task")
    assert foreign.not_applicable
    cycle = ReadFailure.parent_cycle("again")
    refused = decide_ownership(None, "phase.toml", "lite", "root", ["lite"], "task", cycle)
    assert refused.failure is not None and refused.failure.refusal.id == ErrorId.PARENT_CYCLE


def test_check_ownership_handles_missing_root_and_non_bead_task() -> None:
    task = _bead("task", Status.OPEN, Stage.DEV)
    store = FakeStore({"task": task})
    missing_root = _stores.check_ownership(store, FakePhase("lite", None), "phase.toml", "task", ["lite"])
    assert missing_root.decision.failure is not None
    assert missing_root.decision.failure.refusal.id == ErrorId.PHASE_UNREADABLE
    assert "root" in repr(missing_root.decision.failure.refusal)
    assert store.reads == ["task"]

    absent = FakeStore({})
    non_bead = _stores.check_ownership(absent, FakePhase("lite", "root"), "phase.toml", "not-a-bead", ["lite"])
    assert non_bead.decision.not_applicable
    assert absent.reads == ["not-a-bead"]


def test_check_ownership_does_not_walk_foreign_profile_and_reuses_first_bead() -> None:
    store = FakeStore({"task": _bead("task", Status.OPEN, Stage.DEV, parent_id="root"),
                       "root": _bead("root", Status.OPEN, Stage.DEV)})
    foreign = _stores.check_ownership(store, FakePhase("other", "root"), "phase.toml", "task", ["lite"])
    assert foreign.decision.not_applicable and store.reads == []
    owned = _stores.check_ownership(store, FakePhase("lite", "root"), "phase.toml", "task", ["lite"])
    assert owned.decision.owned and owned.task_bead.id == "task"
    assert store.reads == ["task", "root"]


def test_cycle_uses_rust_read_failure_and_refuses_with_repeated_id() -> None:
    store = FakeStore({"a": _bead("a", Status.OPEN, Stage.DEV, parent_id="b"),
                       "b": _bead("b", Status.OPEN, Stage.DEV, parent_id="a")})
    result = _stores.read_parent_chain(store, "a")
    assert isinstance(result, ReadFailure)
    decision = decide_ownership(None, "phase.toml", "lite", "root", ["lite"], "a", result)
    assert decision.failure is not None
    failure = decision.failure
    assert failure.refusal.id == ErrorId.PARENT_CYCLE
    refusal = HookReply.refused(failure.refusal).to_json(Hook.TASK_CLOSE)
    assert "fix the parent of a in bd so the chain ends at a root" in refusal
    assert store.reads == ["a", "b"]


def test_error_id_fixes_are_available_on_python_reply_surface() -> None:
    bead = HookReply.refused(Refusal(ErrorId.BEAD_NOT_CLOSED, bead="b"))
    inbox = HookReply.refused(Refusal(ErrorId.INBOX_NOT_CLEAR))
    assert "BEAD_NOT_CLOSED" in bead.to_json(Hook.TASK_CLOSE)
    assert "b is not closed" in bead.to_json(Hook.TASK_CLOSE)
    assert "INBOX_NOT_CLEAR" in inbox.to_json(Hook.TASK_CLOSE)


def test_run_hook_uses_injected_runner_ports(monkeypatch, capsys) -> None:
    request = SimpleNamespace(phase="p")
    store = object()
    calls = []

    class RequestParser:
        @staticmethod
        def parse(_stdin):
            return request

    class StoreFactory:
        @staticmethod
        def for_phase(phase):
            assert phase == "p"
            return store

    class Phases:
        pass

    monkeypatch.setattr(_stores, "HookRequest", RequestParser)
    monkeypatch.setattr(_stores, "CacheStore", StoreFactory)
    monkeypatch.setattr(_stores, "PhaseFilesCli", Phases)
    monkeypatch.setattr(_stores.sys, "stdin", io.StringIO("controlled"))

    def hook_fn(req, beads, phases):
        calls.append((req, beads, phases))
        return HookReply.pass_through()

    _stores.run_hook(hook_fn, Hook.TASK_CLOSE)
    assert calls == [(request, store, calls[0][2])]
    assert isinstance(calls[0][2], Phases)
    assert json.loads(capsys.readouterr().out) == {"result": "pass-through"}
