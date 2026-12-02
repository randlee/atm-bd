"""Resolve a task's lite phase from its parent-child path; keep CLI effects at the entry point."""

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import atm_bd_types as types
from atm_bd_types._stores import CacheStore, PhaseFilesCli
from close_helpers import git_ancestor

TIMEOUT_MS = 2500


@dataclass(frozen=True)
class OwnedPhase:
    phase: types.PhaseFile
    name: str
    repo_root: Path
    bead_base: str | None


def repo_root(start: Path) -> Path | None:
    return next(
        (path for path in (start, *start.parents) if (path / ".beads").is_dir()), None
    )


def _not_found(message: str) -> bool:
    message = message.lower()
    return "no issue found matching" in message or "no issues found" in message


def bd_dep_tree(root: Path, task_id: str, phase: str):
    try:
        result = subprocess.run(
            ["bd", "dep", "tree", task_id, "--max-depth", "50", "--json"],
            check=False,
            capture_output=True,
            text=True,
            cwd=root,
            timeout=TIMEOUT_MS / 1000,
        )
        if result.returncode:
            if _not_found(f"{result.stderr}\n{result.stdout}"):
                return types.Refusal(types.ErrorId.BEAD_NOT_FOUND, bead=task_id)
            return types.Refusal(
                types.ErrorId.CACHE_UNAVAILABLE,
                phase=phase,
                reason=result.stderr.strip(),
            )
        rows = json.loads(result.stdout)
        if isinstance(rows, dict) and _not_found(str(rows.get("error", ""))):
            return types.Refusal(types.ErrorId.BEAD_NOT_FOUND, bead=task_id)
        return rows
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as error:
        return types.Refusal(
            types.ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=str(error)
        )


def owned_phase(req, phases, root: Path, dep_tree):
    candidates = []
    for path in sorted((root / ".atm-bd").glob("phase-*.toml")):
        phase = phases.load(str(path), "lite")
        if isinstance(phase, types.Refusal):
            continue
        if phase.key("root"):
            candidates.append(
                (path.stem.removeprefix("phase-"), phase, phase.key("root"))
            )
    if not candidates:
        return None
    rows = dep_tree(req.task_id)
    if isinstance(rows, types.Refusal):
        return None if rows.id == types.ErrorId.BEAD_NOT_FOUND else rows
    try:
        task = rows[0]
        rows_by_id = {row["id"]: row for row in rows}
        bead_base = task.get("metadata", {}).get("base")
        for name, phase, phase_root in candidates:
            current = rows_by_id.get(phase_root)
            while current is not None:
                current_id = current["id"]
                if current_id == task["id"]:
                    return OwnedPhase(phase, name, root, bead_base)
                edge = current["edge_from_parent"]
                if edge != "parent-child":
                    break
                parent_id = current["parent_id"]
                current = rows_by_id.get(parent_id)
    except (KeyError, TypeError, IndexError) as error:
        return types.Refusal(
            types.ErrorId.CACHE_UNAVAILABLE, phase=req.phase, reason=str(error)
        )
    return None


def record_phase(root: Path, bead_id: str, phase_root: str) -> None:
    try:
        result = subprocess.run(
            ["bd", "update", bead_id, "--set-metadata", f"phase_bead={phase_root}"],
            check=False,
            capture_output=True,
            text=True,
            cwd=root,
            timeout=TIMEOUT_MS / 1000,
        )
        if result.returncode:
            print(
                f"warning: unable to record phase for {bead_id}: {result.stderr.strip()}",
                file=sys.stderr,
            )
    except (OSError, subprocess.SubprocessError) as error:
        print(
            f"warning: unable to record phase for {bead_id}: {error}", file=sys.stderr
        )


def bead_base(root: Path, task_id: str, phase: str):
    try:
        result = subprocess.run(
            ["bd", "show", task_id, "--json"],
            check=False,
            capture_output=True,
            text=True,
            cwd=root,
            timeout=TIMEOUT_MS / 1000,
        )
        if result.returncode:
            return types.Refusal(
                types.ErrorId.CACHE_UNAVAILABLE,
                phase=phase,
                reason=result.stderr.strip(),
            )
        rows = json.loads(result.stdout)
        return rows[0].get("metadata", {}).get("base")
    except (
        OSError,
        subprocess.SubprocessError,
        json.JSONDecodeError,
        IndexError,
        KeyError,
        TypeError,
    ) as error:
        return types.Refusal(
            types.ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=str(error)
        )


def close_dispatch(
    req, phases, root, cache_factory, function, ancestry, read_base=bead_base
):
    beads = cache_factory(req.phase)
    if isinstance(beads, types.Refusal):
        return types.HookReply.refused(beads)
    bead = beads.show(req.task_id)
    if isinstance(bead, types.Refusal):
        return (
            types.HookReply.not_applicable()
            if bead.id == types.ErrorId.BEAD_NOT_FOUND
            else types.HookReply.refused(bead)
        )
    if (
        bead.stage
        not in (types.Stage.DEV, types.Stage.FIX, types.Stage.QA, types.Stage.LAND)
        or not bead.phase
    ):
        return types.HookReply.not_applicable()
    for path in sorted((root / ".atm-bd").glob("phase-*.toml")):
        phase = phases.load(str(path), "lite")
        if isinstance(phase, types.Refusal) or phase.key("root") != bead.phase:
            continue
        name = path.stem.removeprefix("phase-")
        beads = cache_factory(name)
        if isinstance(beads, types.Refusal):
            return types.HookReply.refused(beads)
        base = read_base(root, req.task_id, name)
        if isinstance(base, types.Refusal):
            return types.HookReply.refused(base)
        return function(req, beads, OwnedPhase(phase, name, root, base), ancestry)
    return types.HookReply.not_applicable()


def dispatch(req, phases, root, dep_tree, cache_factory, function, ancestry):
    owner = owned_phase(req, phases, root, dep_tree)
    if isinstance(owner, types.Refusal):
        return types.HookReply.refused(owner)
    if owner is None:
        return types.HookReply.not_applicable()
    beads = cache_factory(owner.name)
    if isinstance(beads, types.Refusal):
        return types.HookReply.refused(beads)
    return function(req, beads, owner, ancestry)


def run_hook(stdin: str, hook: types.Hook, function):
    request = types.HookRequest.parse(stdin)
    if isinstance(request, types.Refusal):
        reply = types.HookReply.refused(request)
    elif (root := repo_root(Path.cwd())) is None:
        reply = types.HookReply.not_applicable()
    else:
        router = close_dispatch if hook == types.Hook.TASK_CLOSE else dispatch
        args = (request, PhaseFilesCli(), root)
        if hook != types.Hook.TASK_CLOSE:
            args += (lambda task_id: bd_dep_tree(root, task_id, request.phase),)
        reply = router(
            *args,
            CacheStore.for_phase,
            function,
            lambda branch, base: git_ancestor(root, branch, base, request.phase),
        )
    return reply.to_json(hook)
