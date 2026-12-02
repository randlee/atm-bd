"""Resolve a task's lite phase from its parent-child path; keep CLI effects at the entry point."""

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import atm_bd_types as types
from atm_bd_types import ErrorId as E
from atm_bd_types import HookReply as Reply
from atm_bd_types import Refusal, Stage
from atm_bd_types._stores import CacheStore, PhaseFilesCli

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


def run_command(args, root):
    return subprocess.run(
        args,
        check=False,
        capture_output=True,
        text=True,
        cwd=root,
        timeout=TIMEOUT_MS / 1000,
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
        rows_by_id = {row["id"]: row for row in rows}
        for name, phase, phase_root in candidates:
            current = rows_by_id.get(phase_root)
            while current is not None:
                if current["id"] == task["id"]:
                    return OwnedPhase(phase, name, root, None)
                if current["edge_from_parent"] != "parent-child":
                    break
                current = rows_by_id.get(current["parent_id"])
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


def dispatch(
    req, phases, root, dep_tree, cache_factory, function, ancestry, close=False
):
    if close:
        beads = cache_factory(req.phase)
        if isinstance(beads, Refusal):
            return Reply.refused(beads)
        bead = beads.show(req.task_id)
        if isinstance(bead, Refusal):
            return (
                Reply.not_applicable()
                if bead.id == E.BEAD_NOT_FOUND
                else Reply.refused(bead)
            )
        if bead.stage not in (Stage.DEV, Stage.FIX, Stage.QA, Stage.LAND):
            return Reply.not_applicable()
        owner = next(
            (
                OwnedPhase(phase, path.stem.removeprefix("phase-"), root, None)
                for path in sorted((root / ".atm-bd").glob("phase-*.toml"))
                if not isinstance((phase := phases.load(str(path), "lite")), Refusal)
                and bead.phase
                and phase.key("root") == bead.phase
            ),
            None,
        )
        if owner:
            try:
                result = run_command(["bd", "show", req.task_id, "--json"], root)
                if result.returncode:
                    raise ValueError(result.stderr.strip())
                base = json.loads(result.stdout)[0].get("metadata", {}).get("base")
                owner = OwnedPhase(owner.phase, owner.name, root, base)
            except (
                OSError,
                subprocess.SubprocessError,
                ValueError,
                IndexError,
                TypeError,
            ) as error:
                refusal = Refusal(
                    E.CACHE_UNAVAILABLE, phase=req.phase, reason=str(error)
                )
                return Reply.refused(refusal)
    else:
        owner = owned_phase(req, phases, root, dep_tree)
    if isinstance(owner, Refusal):
        return Reply.refused(owner)
    if owner is None:
        return Reply.not_applicable()
    beads = cache_factory(owner.name)
    if isinstance(beads, Refusal):
        return Reply.refused(beads)
    return function(req, beads, owner, ancestry)


def git_ancestor(root: Path, branch: str, base: str, phase: str):
    base_ref = f"origin/{base.removeprefix('origin/')}"
    branch_ref = f"origin/{branch.removeprefix('origin/')}"
    try:
        fetch = run_command(
            [
                "git",
                "fetch",
                "origin",
                base_ref.removeprefix("origin/"),
                branch_ref.removeprefix("origin/"),
            ],
            root,
        )
        if fetch.returncode:
            return Refusal(
                E.CACHE_UNAVAILABLE,
                phase=phase,
                reason=fetch.stderr.strip() or f"git fetch exited {fetch.returncode}",
            )
        return run_command(
            ["git", "merge-base", "--is-ancestor", base_ref, branch_ref], root
        ).returncode
    except (OSError, subprocess.SubprocessError) as error:
        return Refusal(E.CACHE_UNAVAILABLE, phase=phase, reason=str(error))


def run_hook(stdin: str, hook: types.Hook, function):
    request = types.HookRequest.parse(stdin)
    if isinstance(request, Refusal):
        reply = Reply.refused(request)
    elif (root := repo_root(Path.cwd())) is None:
        reply = Reply.not_applicable()
    else:
        reply = dispatch(
            request,
            PhaseFilesCli(),
            root,
            lambda task_id: bd_dep_tree(root, task_id, request.phase),
            CacheStore.for_phase,
            function,
            lambda branch, base: git_ancestor(root, branch, base, request.phase),
            close=hook == types.Hook.TASK_CLOSE,
        )
    return reply.to_json(hook)
