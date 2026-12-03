"""Shared task.close envelope, applicability and dev/fix policy flow."""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import atm_bd_types as types
from atm_bd_types import ErrorId as E
from atm_bd_types import Hook, HookReply, Refusal, Stage, Status

from . import applies, git, phase
from .beads import BdCli


def _reply_refusal(refusal: Refusal) -> HookReply:
    return HookReply.refused(refusal)


def _close_dev_fix(req: Any, bead: Any, cfg: Any, reader: BdCli, policy: Any) -> HookReply:
    transition = types.CloseTransition.select(req, bead)
    if isinstance(transition, Refusal):
        return _reply_refusal(transition)
    if transition == types.CloseTransition.GIVE_BACK:
        if bead.status in (Status.IN_PROGRESS, Status.HOOKED) and bead.assignee == req.caller:
            return HookReply.refused(Refusal(E.BEAD_STILL_CLAIMED, bead=bead.id))
        return HookReply.pass_through()
    if transition != types.CloseTransition.WORK_CLOSE:
        return HookReply.not_applicable()

    evidence = req.fix_evidence()
    if isinstance(evidence, Refusal):
        return _reply_refusal(evidence)
    sha = evidence.sha
    if sha:
        exists = git.sha_exists(phase.main_repo(cfg, Path.cwd()), sha, req.phase)
        if isinstance(exists, Refusal):
            return _reply_refusal(exists)
        if not exists:
            return _reply_refusal(Refusal(E.FIX_EVIDENCE, cause="fixed sha is not present in the local repository"))

    verify = getattr(policy, "verify_dev_evidence", policy)
    refusal = verify(req, bead)
    if refusal is not None:
        return _reply_refusal(refusal)
    if bead.status != Status.CLOSED:
        return _reply_refusal(Refusal(E.BEAD_NOT_CLOSED, bead=bead.id))

    inbox = reader.inbox_counts(req.caller)
    if isinstance(inbox, Refusal):
        return _reply_refusal(inbox)
    if inbox != (0, 0):
        return _reply_refusal(Refusal(E.INBOX_NOT_CLEAR, unread=inbox[0], pending_ack=inbox[1]))
    return HookReply.pass_through()


def run(policy: Callable[[Any, Any], Refusal | None] | Any) -> str:
    """Run a task.close hook and serialize its one typed reply."""
    try:
        req = types.HookRequest.parse(sys.stdin.read())
    except Exception as error:  # noqa: BLE001 - every hook exception must serialize as a refusal.
        req = Refusal(E.REQUEST_INVALID, field="request", cause=str(error))
    if isinstance(req, Refusal):
        reply = HookReply.refused(req)
        return reply.to_json(Hook.TASK_CLOSE)

    cwd = Path.cwd().resolve()
    try:
        reader = BdCli(cwd, req.phase)
        bead = reader.show(req.task_id)
        if isinstance(bead, Refusal):
            reply = HookReply.not_applicable() if bead.id == E.BEAD_NOT_FOUND else HookReply.refused(bead)
            return reply.to_json(Hook.TASK_CLOSE)

        candidates = {}
        load_errors = {}
        for path in sorted((cwd / ".atm-bd").glob("phase-*.toml")):
            name = path.stem.removeprefix("phase-")
            item = phase.load(path)
            if not isinstance(item, Refusal):
                candidates[name] = item
            else:
                load_errors[name] = item
        phase_name = phase.task_phase(bead, req, candidates)
        if not phase_name or phase_name not in candidates:
            if phase_name == req.phase and req.phase in load_errors:
                return HookReply.refused(load_errors[req.phase]).to_json(Hook.TASK_CLOSE)
            return HookReply.not_applicable().to_json(Hook.TASK_CLOSE)
        config = candidates[phase_name]
        reader = BdCli(cwd, phase_name)

        applies_result = applies.phase_applies(req.task_id, phase_name, cwd, reader, bead)
        if isinstance(applies_result, Refusal):
            return HookReply.refused(applies_result).to_json(Hook.TASK_CLOSE)
        if not applies_result:
            return HookReply.not_applicable().to_json(Hook.TASK_CLOSE)
        if bead.stage not in (Stage.DEV, Stage.FIX):
            return HookReply.not_applicable().to_json(Hook.TASK_CLOSE)
        reply = _close_dev_fix(req, bead, config, reader, policy)
    except Exception as error:  # noqa: BLE001 - every hook exception must serialize as a refusal.
        reply = HookReply.refused(Refusal(E.CACHE_UNAVAILABLE, phase=req.phase, reason=str(error)))
    return reply.to_json(Hook.TASK_CLOSE)
