"""Cron facts adapted from atm-bd-orchestration 9ab8be4 collect/{atm,beads,provider}."""

from __future__ import annotations

import json
import shlex
import subprocess
import tomllib
from pathlib import Path

from atm_bd_types import (
    ErrorId,
    Refusal,
    TaskFact,
    TaskState,
)

from atm_bd.cron_errors import CronFailure, start_failure


def _command(args: list[str], repo: Path) -> str:
    result = subprocess.run(args, cwd=repo, capture_output=True, text=True, check=False, timeout=8)
    if result.returncode:
        raise ValueError(f"{' '.join(args[:3])}: {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout


def close_parents(phase: str, profile_root: Path) -> list[str]:
    with (profile_root / "profile.toml").open("rb") as source:
        close_types = tomllib.load(source).get("close_types", [])

    def bd(args: list[str]) -> str:
        cmd = ["bd", *args]
        try:
            return _command(cmd, Path.cwd())
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            line = shlex.join(cmd)
            raise CronFailure(
                Refusal(ErrorId.PHASE_BEADS_INVALID, phase=phase),
                formatted=f"bd command failed: {line}: {error}. Run `{line}` in the repo; "
                "check bd is on PATH and the phase beads db opens.",
            ) from error

    rows = json.loads(bd(["list", "-l", f"phase-{phase}", "--exclude-label", "anchor", "--all", "-n", "0", "--json"]))
    children: dict[str, list[dict]] = {}
    for row in rows:
        if parent := row.get("parent"):
            children.setdefault(parent, []).append(row)
    closed = []
    while True:
        ready = [
            row
            for row in rows
            if row["id"] in children
            and row.get("issue_type") in close_types
            and not row.get("assignee")
            and row.get("status") != "closed"
            and all(child.get("status") == "closed" for child in children[row["id"]])
        ]
        if not ready:
            return closed
        for row in sorted(ready, key=lambda item: item["id"]):
            bd(["close", row["id"], "--reason", "children closed", "--json"])
            row["status"] = "closed"
            closed.append(row["id"])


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
