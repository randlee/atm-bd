"""Lazy composition of framework stores without a types-to-core dependency."""
from __future__ import annotations

import sys
from importlib import import_module
from typing import Any, NamedTuple

from atm_bd_types._native import (
    ErrorId,
    Hook,
    HookReply,
    HookRequest,
    OwnershipDecision,
    ReadFailure,
    Refusal,
)
from atm_bd_types._native import (
    decide_ownership as _decide_ownership,
)


def _unavailable(error: ErrorId, **context: str) -> Refusal:
    return Refusal(error, reason="the atm_bd_core package is missing; install it with `uv add atm-bd-core`", **context)


def _core() -> Any:
    try:
        return import_module("atm_bd_core.store")
    except ModuleNotFoundError as exc:
        if exc.name not in ("atm_bd_core", "atm_bd_core.store"):
            raise
        return None


class ParentChain(NamedTuple):
    bead_ids: list[str]
    task_bead: Any


def read_parent_chain(beads: Any, task_id: str) -> ParentChain | ReadFailure:
    """Read each bead once, from task through the first parentless bead."""
    chain: list[str] = []
    seen: set[str] = set()
    bead_id: str | None = task_id
    task_bead: Any = None
    while bead_id is not None:
        if bead_id in seen:
            return ReadFailure.parent_cycle(bead_id)
        seen.add(bead_id)
        bead = beads.show(bead_id)
        if isinstance(bead, Refusal):
            return ReadFailure.bead(bead_id, bead)
        if task_bead is None:
            task_bead = bead
        chain.append(bead.id)
        bead_id = bead.parent_id
    return ParentChain(chain, task_bead)


class OwnershipCheck(NamedTuple):
    decision: OwnershipDecision
    task_bead: Any | None


def check_ownership(beads: Any, phase: Any, path: str, task_id: str, profiles: list[str]) -> OwnershipCheck:
    args = (path, phase.profile, phase.key("root"), profiles, task_id)
    decision = _decide_ownership(None, *args)
    if decision.not_applicable:
        return OwnershipCheck(decision, None)
    if decision.chain_required:
        chain = read_parent_chain(beads, task_id)
        if isinstance(chain, ReadFailure):
            decision = _decide_ownership(None, *args, chain)
            return OwnershipCheck(decision, None)
        decision = _decide_ownership(chain.bead_ids, *args)
        return OwnershipCheck(decision, chain.task_bead)
    return OwnershipCheck(decision, None)


def run_hook(hook_fn: Any, hook_kind: Hook) -> None:
    """Shared entry-point I/O: parse, construct ports, invoke the hook, serialize."""
    request = HookRequest.parse(sys.stdin.read())
    if isinstance(request, Refusal):
        reply = HookReply.refused(request)
    else:
        beads = CacheStore.for_phase(request.phase)
        if isinstance(beads, Refusal):
            reply = HookReply.refused(beads)
        else:
            reply = hook_fn(request, beads, PhaseFilesCli())
    print(reply.to_json(hook_kind))


class PhaseFilesCli:
    def load(self, path: str) -> Any:
        core = _core()
        if core is None:
            return _unavailable(ErrorId.PHASE_UNREADABLE, path=path)
        return core.PhaseFilesCli().load(path)


class CacheStore:
    def __init__(self, store: Any) -> None:
        self._store = store

    @staticmethod
    def for_phase(phase: str) -> Any:
        core = _core()
        if core is None:
            return _unavailable(ErrorId.CACHE_UNAVAILABLE, phase=phase)
        result = core.CacheStore.for_phase(phase)
        return result if isinstance(result, Refusal) else CacheStore(result)

    def refresh(self, bead_ids: list[str | None]) -> Any:
        return self._store.refresh(bead_ids)

    def show(self, bead_id: str | None) -> Any:
        return self._store.show(bead_id)

    def target_layer(self, checked_bead: Any) -> Any:
        return self._store.target_layer(checked_bead)

    def update(self, patch: Any, actor: str) -> Any:
        return self._store.update(patch, actor)

    def list(self, phase: str) -> Any:
        return self._store.list(phase)

    def ready(self, phase: str) -> Any:
        return self._store.ready(phase)
