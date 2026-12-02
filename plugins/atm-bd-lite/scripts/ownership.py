"""Resolve a task's lite phase from its parent-child path; keep CLI effects at the entry point."""

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

import atm_bd_types as types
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


def git_ancestor(root: Path, branch: str, base: str, phase: str):
    base_ref = f"origin/{base.removeprefix('origin/')}"
    branch_ref = f"origin/{branch.removeprefix('origin/')}"
    try:
        fetch = subprocess.run(
            [
                "git",
                "fetch",
                "origin",
                base_ref.removeprefix("origin/"),
                branch_ref.removeprefix("origin/"),
            ],
            check=False,
            capture_output=True,
            text=True,
            cwd=root,
            timeout=TIMEOUT_MS / 1000,
        )
        if fetch.returncode:
            return types.Refusal(
                types.ErrorId.CACHE_UNAVAILABLE,
                phase=phase,
                reason=fetch.stderr.strip() or f"git fetch exited {fetch.returncode}",
            )
        return subprocess.run(
            ["git", "merge-base", "--is-ancestor", base_ref, branch_ref],
            check=False,
            capture_output=True,
            text=True,
            cwd=root,
            timeout=TIMEOUT_MS / 1000,
        ).returncode
    except (OSError, subprocess.SubprocessError) as error:
        return types.Refusal(
            types.ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=str(error)
        )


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
        reply = types.HookReply.refused(
            types.Refusal(
                types.ErrorId.CACHE_UNAVAILABLE,
                phase=request.phase,
                reason="no .beads directory",
            )
        )
    else:
        reply = dispatch(
            request,
            PhaseFilesCli(),
            root,
            lambda task_id: bd_dep_tree(root, task_id, request.phase),
            CacheStore.for_phase,
            function,
            lambda branch, base: git_ancestor(root, branch, base, request.phase),
        )
    return reply.to_json(hook)
