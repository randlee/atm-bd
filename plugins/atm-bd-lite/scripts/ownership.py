"""Resolve a task's lite phase from bd's task-to-root parent path."""
import json
import subprocess
from pathlib import Path

import atm_bd_types as types

TIMEOUT_MS = 2500


def owned_phase(req, phases):
    root_dir = next((p for p in (Path.cwd(), *Path.cwd().parents) if (p / ".beads").is_dir()), None)
    if root_dir is None:
        return types.Refusal(types.ErrorId.CACHE_UNAVAILABLE, phase=req.phase, reason="no .beads directory")
    try:
        result = subprocess.run(["bd", "dep", "tree", req.task_id, "--max-depth", "50", "--json"],
                                check=True, capture_output=True, text=True, cwd=root_dir,
                                timeout=TIMEOUT_MS / 1000)
        rows = json.loads(result.stdout)
        task = rows[0]
        if task["issue_type"] != "task":
            return None
        rows_by_id = {row["id"]: row for row in rows}
        labels = task["labels"]
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, KeyError, TypeError, IndexError) as error:
        return types.Refusal(types.ErrorId.CACHE_UNAVAILABLE, phase=req.phase, reason=str(error))
    for label in labels:
        if not label.startswith("phase-"):
            continue
        name = label.removeprefix("phase-")
        path = root_dir / ".atm-bd" / f"phase-{name}.toml"
        phase = phases.load(str(path), "lite")
        if isinstance(phase, types.Refusal):
            if phase.id == types.ErrorId.PROFILE_MISMATCH:
                continue
            return phase
        root = phase.key("root")
        if root is None:
            if name != req.phase:
                continue
            return types.Refusal(types.ErrorId.PHASE_UNREADABLE, path=str(path), profile="lite",
                                 reason="missing key root")
        current = rows_by_id.get(root)
        while current is not None and current["id"] != task["id"]:
            if current["edge_from_parent"] != "parent-child":
                break
            current = rows_by_id.get(current["parent_id"])
        if current is not None and current["id"] == task["id"]:
            return phase, root_dir, name
    return None
