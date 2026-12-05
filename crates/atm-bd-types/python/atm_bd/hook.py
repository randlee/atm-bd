"""Shared task.close envelope and dev/fix policy flow."""

from __future__ import annotations

import json
import shlex
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import atm_bd_types as types
from atm_bd_types import ErrorId as E
from atm_bd_types import Hook, HookAction, HookReply, Refusal, Stage, Status

from . import git, phase
from .beads import BdCli, BeadReader, PhaseTreeBead
from .doctor import doctor_reply
from .identity import caller_identity
from .profile import ClosePolicy


def _load_phase_config_for_hook(path: str) -> Any:
    """Keep old phase close hooks usable when only the new phase-lead key is absent."""
    return types.load_phase_config(path, allow_missing_phase_lead=True)


def _close_dev_fix(
    req: types.HookRequest,
    bead: types.Bead,
    config: types.PhaseConfig,
    reader: BeadReader,
    policy: ClosePolicy,
    registration_cwd: Path,
    phase_name: str,
) -> HookReply:
    transition = types.CloseTransition.select(req, bead)
    if isinstance(transition, Refusal):
        return HookReply.refused(transition)
    if transition == types.CloseTransition.GIVE_BACK:
        if bead.status in (Status.IN_PROGRESS, Status.HOOKED) and bead.assignee == req.caller:
            return HookReply.refused(Refusal(E.BEAD_STILL_CLAIMED, bead=bead.id))
        return _accepted_close(req, phase_name)
    if transition != types.CloseTransition.WORK_CLOSE:
        return HookReply.not_applicable()

    evidence = req.fix_evidence()
    if isinstance(evidence, Refusal):
        return HookReply.refused(evidence)
    if evidence.sha:
        exists = git.sha_exists(phase.main_repo(config, registration_cwd), evidence.sha, req.phase)
        if isinstance(exists, Refusal):
            return HookReply.refused(exists)
        if not exists:
            return HookReply.refused(Refusal(E.FIX_EVIDENCE, cause="fixed sha is not present in the local repository"))

    refusal = policy.verify_dev_evidence(req, bead)
    if refusal is not None:
        return HookReply.refused(refusal)
    if bead.status != Status.CLOSED:
        return HookReply.refused(Refusal(E.BEAD_NOT_CLOSED, bead=bead.id))

    inbox = reader.inbox_counts(req.caller)
    if isinstance(inbox, Refusal):
        return HookReply.refused(inbox)
    if inbox != (0, 0):
        return HookReply.refused(Refusal(E.INBOX_NOT_CLEAR, unread=str(inbox[0]), pending_ack=str(inbox[1])))
    return _accepted_close(req, phase_name)


def _accepted_close(req: types.HookRequest, phase_name: str) -> HookReply:
    """Run the original close action, then trigger cron for the same phase."""
    return HookReply.handled([HookAction.close_original(req), HookAction.cron_trigger(phase_name)])


def _phase_scope(bead: types.Bead, config: types.PhaseConfig, reader: BeadReader) -> tuple[list[Any], str] | Refusal:
    root = config.plugin.settings.get("root")
    if not isinstance(root, str) or not root:
        return Refusal(E.PHASE_CONFIG_INVALID, cause="missing plugin.root")
    tree = reader.phase_tree(root)
    if isinstance(tree, Refusal):
        return tree
    return tree, root


def qa_land_gate(bead: types.Bead, tree: list[PhaseTreeBead], root: str) -> Refusal | None:
    stacks = [item.id for item in tree if item.stage == Stage.STACK]
    stack = bead.stack_bead if bead.stack_bead in stacks else (stacks[0] if len(stacks) == 1 else None)
    excluded = {bead.id, root, stack}
    # A downstream task cannot close before the current task closes.
    dependent = {bead.id}
    while True:
        downstream = {item.id for item in tree if any(blocker in dependent for blocker in item.blockers)}
        downstream.update(item.parent for item in tree if item.id in dependent and item.parent is not None)
        new = downstream - dependent
        if not new:
            break
        dependent.update(new)
    excluded.update(dependent)
    blocked = sorted(item.id for item in tree if item.status != Status.CLOSED and item.id not in excluded)
    if not blocked:
        return None
    command = shlex.join(["bd", "close", *blocked])
    return Refusal(E.PHASE_BEADS_OPEN, ids=blocked, close_cmd=command)


def handle(
    req: types.HookRequest,
    policy: ClosePolicy,
    registration_cwd: Path,
    reader: BeadReader,
    config_loader: Callable[[str], Any] = _load_phase_config_for_hook,
) -> HookReply:
    """Apply phase routing and the shared dev/fix close flow using injected readers."""
    phase_paths = sorted((registration_cwd / ".atm-bd").glob("phase-*.toml"))
    if not phase_paths:
        return HookReply.not_applicable()

    bead = reader.show(req.task_id)
    if isinstance(bead, Refusal):
        return HookReply.not_applicable() if bead.id == E.BEAD_NOT_FOUND else HookReply.refused(bead)

    configs = {}
    errors = {}
    bad_roots = {}
    for path in phase_paths:
        name = path.stem.removeprefix("phase-")
        config = config_loader(str(path))
        if isinstance(config, Refusal):
            errors[name] = config
            root = phase.root_hint(path)
            if root is not None:
                bad_roots[root] = config
        else:
            configs[name] = config

    phase_name = phase.task_phase(bead, req, configs)
    if bead.phase is not None and bead.phase in bad_roots:
        return HookReply.refused(bad_roots[bead.phase])
    if not phase_name:
        return HookReply.not_applicable()
    config = configs.get(phase_name)
    if config is None:
        if phase_name in errors:
            return HookReply.refused(errors[phase_name])
        return HookReply.not_applicable()
    scope = _phase_scope(bead, config, reader)
    if isinstance(scope, Refusal):
        return HookReply.refused(scope)
    tree, root = scope
    if bead.id != root and all(item.id != bead.id for item in tree):
        return HookReply.not_applicable()
    if bead.stage in (Stage.QA, Stage.LAND):
        refusal = qa_land_gate(bead, tree, root)
        return HookReply.refused(refusal) if refusal is not None else HookReply.not_applicable()
    if bead.stage not in (Stage.DEV, Stage.FIX):
        return HookReply.not_applicable()
    return _close_dev_fix(req, bead, config, reader, policy, registration_cwd, phase_name)


def run(
    policy: ClosePolicy,
    stdin: str | None = None,
    cwd: Path | None = None,
    reader: BeadReader | None = None,
) -> str:
    """Parse one task.close request, run the shared flow, and serialize its reply."""
    try:
        raw = sys.stdin.read() if stdin is None else stdin
        doctor = doctor_reply(raw, cwd)
        if doctor is not None:
            return json.dumps(doctor)
        req = types.HookRequest.parse(raw)
    except Exception as error:  # noqa: BLE001 - every hook exception becomes a refusal.
        req = Refusal(E.REQUEST_INVALID, field="request", cause=str(error))
    if isinstance(req, Refusal):
        return HookReply.refused(req).to_json(Hook.TASK_CLOSE)

    registration_cwd = Path.cwd().resolve() if cwd is None else cwd.resolve()
    try:
        with caller_identity(req.caller):
            beads = reader or BdCli(registration_cwd, req.phase)
            reply = handle(req, policy, registration_cwd, beads)
    except Exception as error:  # noqa: BLE001 - every hook exception becomes a refusal.
        reply = HookReply.refused(Refusal(E.CACHE_UNAVAILABLE, phase=req.phase, reason=str(error)))
    return reply.to_json(Hook.TASK_CLOSE)
