"""Cron facts adapted from atm-bd-orchestration 9ab8be4 collect/{atm,beads,provider}."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from atm_bd_types import (
    ErrorId,
    Refusal,
    StackFact,
    Stage,
    TaskFact,
    TaskState,
)
from atm_bd_types._native import stack_of

from atm_bd.cron_errors import start_failure


def _command(args: list[str], repo: Path) -> str:
    result = subprocess.run(args, cwd=repo, capture_output=True, text=True, check=False, timeout=8)
    if result.returncode:
        raise ValueError(f"{' '.join(args[:3])}: {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout


def collect_tasks(repo: Path, beads: list, team: str) -> list[TaskFact]:
    try:
        rows = json.loads(_command(["atm", "task", "list", "--all", "--json", "--team", team], repo))
        if not isinstance(rows, list):
            raise TypeError("atm task list must return an array")
        ids = {bead.id for bead in beads}
        states = {"assigned": TaskState.ASSIGNED, "active": TaskState.ACTIVE, "complete": TaskState.COMPLETE}
        return [  # every task of the team counts toward the cap, with or without a bead
            TaskFact(
                row["task_id"],
                row["assignee"],
                states.get(row["state"], TaskState.COMPLETE),
                row["task_id"] if row["task_id"] in ids else None,
            )
            for row in rows
            if row.get("team") == team
        ]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as error:
        raise start_failure(Refusal(ErrorId.ATM_UNAVAILABLE, reason=str(error))) from error


def collect_stack(beads: list, phase_file):
    candidates = [bead for bead in beads if bead.stage == Stage.STACK]
    if not candidates:
        return None
    if len(candidates) != 1:
        raise ValueError("phase must have at most one stack bead")
    stack = stack_of(candidates[0])
    trunk = phase_file.key("integration_branch")
    if stack is None:
        raise ValueError("stack ledger is required")
    if not trunk:
        raise ValueError("top-level integration_branch is required")
    return StackFact(candidates[0], stack, trunk, None)
