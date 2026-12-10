"""Resolve a task's lite phase from its parent-child path; keep CLI effects at the entry point."""

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import atm_bd_types as types
from atm_bd import COMMAND_TIMEOUT_SECONDS
from atm_bd.beads import _not_found
from atm_bd.doctor import doctor_reply
from atm_bd.identity import caller_identity
from atm_bd.store.phase import PhaseFilesCli
from atm_bd_types import ErrorId as E
from atm_bd_types import HookReply as Reply
from atm_bd_types import Refusal, Stage


@dataclass(frozen=True)
class OwnedPhase:
    phase: types.PhaseFile
    name: str
    repo_root: Path
    task_phase: str | None = None


def repo_root(start: Path) -> Path | None:
    return next(
        (path for path in (start, *start.parents) if (path / ".beads").is_dir()), None
    )


def run_command(args, root):
    return subprocess.run(
        args,
        check=False,
        capture_output=True,
        text=True,
        cwd=root,
        timeout=COMMAND_TIMEOUT_SECONDS,
    )


def bd_dep_tree(root: Path, task_id: str, phase: str):
    try:
        result = run_command(
            ["bd", "dep", "tree", task_id, "--max-depth", "50", "--json"], root
        )
        if result.returncode:
            if _not_found(f"{result.stderr}\n{result.stdout}"):
                return Refusal(E.BEAD_NOT_FOUND, bead=task_id)
            return Refusal(
                E.CACHE_UNAVAILABLE,
                phase=phase,
                reason=result.stderr.strip(),
            )
        rows = json.loads(result.stdout)
        if isinstance(rows, dict) and _not_found(str(rows.get("error", ""))):
            return Refusal(E.BEAD_NOT_FOUND, bead=task_id)
        return rows
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as error:
        return Refusal(E.CACHE_UNAVAILABLE, phase=phase, reason=str(error))


def _parent_path(root_id, task_id, rows_by_id):
    pending = [root_id]
    visited = set()
    while pending:
        bead_id = pending.pop()
        if bead_id == task_id:
            return True
        if bead_id in visited:
            continue
        visited.add(bead_id)
        for row in rows_by_id.get(bead_id, ()):
            if row["edge_from_parent"] == "parent-child":
                pending.append(row["parent_id"])
    return False


def owned_phase(req, phases, root: Path, dep_tree):
    candidates = []
    for path in sorted((root / ".atm-bd").glob("phase-*.toml")):
        phase = phases.load(str(path), "lite")
        if not isinstance(phase, Refusal) and phase.key("root"):
            candidates.append(
                (path.stem.removeprefix("phase-"), phase, phase.key("root"))
            )
    if not candidates:
        return None
    rows = dep_tree(req.task_id)
    if isinstance(rows, Refusal):
        return None if rows.id == E.BEAD_NOT_FOUND else rows
    try:
        task = rows[0]
        task_id = task["id"]
        rows_by_id = {}
        for row in rows:
            rows_by_id.setdefault(row["id"], []).append(row)
        matches = [
            (name, phase, phase_root)
            for name, phase, phase_root in candidates
            if _parent_path(phase_root, task_id, rows_by_id)
        ]
        roots = {match[2] for match in matches}
        if len(roots) > 1:
            return Refusal(
                E.PHASE_CONFIG_INVALID,
                what=(
                    f"Task {task_id} belongs to multiple phase roots ({', '.join(sorted(roots))}); "
                    "remove the extra parent-child links and retry"
                ),
            )
        if matches:
            name, phase, _ = matches[0]
            return OwnedPhase(
                phase,
                name,
                root,
                task_phase=(task.get("metadata") or {}).get("phase_bead"),
            )
    except (KeyError, TypeError, IndexError) as error:
        return Refusal(E.CACHE_UNAVAILABLE, phase=req.phase, reason=str(error))
    return None


def record_phase(root: Path, bead_id: str, phase_root: str) -> None:
    try:
        result = run_command(
            ["bd", "update", bead_id, "--set-metadata", f"phase_bead={phase_root}"],
            root,
        )
        if result.returncode:
            raise ValueError(result.stderr.strip())
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        print(
            f"warning: unable to record phase for {bead_id}: {error}", file=sys.stderr
        )


LITE_STAGES = frozenset({Stage.DEV, Stage.FIX, Stage.QA, Stage.LAND})


def prepare_assignment(
    beads, owner, task_id, agent, caller, *, stages: frozenset[Stage] = LITE_STAGES
):
    """Apply the shared task.assign checks and guarded bead writes."""
    from atm_bd_types import AssignTransition as Transition
    from atm_bd_types import BeadPatch, ErrorId

    phase = owner.phase
    if isinstance(bead := beads.show(task_id), Refusal):
        if bead.id == ErrorId.BEAD_NOT_FOUND:
            return False
        return bead
    if bead.stage not in stages:
        return False
    if agent is None:
        return Refusal(ErrorId.REQUEST_INVALID, field="assignee")
    if caller != phase.phase_lead:
        return Refusal(ErrorId.ASSIGN_NOT_LEAD, lead=phase.phase_lead)
    if bead.open_blockers:
        return Refusal(ErrorId.BEAD_NOT_READY, bead=bead.id, ids=bead.open_blockers)

    match Transition.select(bead.status, bead.assignee, agent):
        case Transition.ASSIGN_SAME:  # T-ASSIGN-01
            patch = None
        case Transition.ASSIGN:  # T-ASSIGN-02
            patch = BeadPatch.assign(bead, agent)
        case Transition.ASSIGN_CLOSED:  # T-ASSIGN-03
            return Refusal(ErrorId.BEAD_CLOSED, bead=bead.id)
        case Transition.ASSIGN_NOT_READY:  # T-ASSIGN-04
            return Refusal(
                ErrorId.BEAD_NOT_READY, bead=bead.id, status=bead.status.name
            )

    if patch and (failed := beads.update(patch, actor=caller)) is not None:
        return failed
    if bead.phase is None:
        record_phase(owner.repo_root, bead.id, phase.key("root"))
    return True


def dispatch(req, phases, root, dep_tree, cache_factory, function):
    owner = owned_phase(req, phases, root, dep_tree)
    if isinstance(owner, Refusal):
        return Reply.refused(owner)
    if owner is None:
        return Reply.not_applicable()
    if owner.task_phase:
        paths = (root / ".atm-bd").glob("phase-*.toml")
        if not any(
            not isinstance((phase := phases.load(str(path), "lite")), Refusal)
            and phase.key("root") == owner.task_phase
            for path in paths
        ):
            return Reply.not_applicable()
    elif not (root / ".atm-bd" / f"phase-{req.phase}.toml").is_file():
        return Reply.not_applicable()
    beads = cache_factory(owner.name)
    if isinstance(beads, Refusal):
        return Reply.refused(beads)
    return function(req, beads, owner)


def run_hook(stdin: str, hook: types.Hook, function):
    doctor = doctor_reply(stdin)
    if doctor is not None:
        return json.dumps(doctor)
    request = types.HookRequest.parse(stdin)
    if isinstance(request, Refusal):
        reply = Reply.refused(request)
    elif (root := repo_root(Path.cwd())) is None:
        reply = Reply.not_applicable()
    else:

        def cache_for_phase(phase):
            try:
                from atm_bd.store.cache import CacheStore
            except ModuleNotFoundError as exc:
                if exc.name != "bd_cache_rs":
                    raise
                return Refusal(
                    types.ErrorId.CACHE_UNAVAILABLE,
                    phase=phase,
                    reason=(
                        "bd_cache_rs is not on PyPI; install the bd-cache-rs 0.2.0 wheel built from beads-cache "
                        "into this environment, then retry"
                    ),
                )
            return CacheStore.for_phase(phase)

        with caller_identity(request.caller):
            reply = dispatch(
                request,
                PhaseFilesCli(),
                root,
                lambda task_id: bd_dep_tree(root, task_id, request.phase),
                cache_for_phase,
                function,
            )
    return reply.to_json(hook)
