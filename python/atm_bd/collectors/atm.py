"""ATM collector: the phase's task rows and whether its cron schedules run. The phase file's team and lead
decide every atm call (REQ-ABD-0091), never the caller's ATM_TEAM or ATM_IDENTITY."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .. import command
from ..command import Err
from . import Failure, Result, failed

SOURCE = "atm"


def collect(phase: str, team: str, lead: str, repo: Path, runner=command.run_result, timeout_s: int = 10) -> Result:
    env = command.repo_env(ATM_IDENTITY=lead, ATM_TEAM=team)
    found: list[list[dict[str, Any]]] = []
    task_argv = ["atm", "task", "list", "--all", "--json", "--team", team, "--as", lead]
    for argv in [task_argv, *(["atm", "cron", "list", "--phase", key, "--json"] for key in (phase, f"{phase}-queues"))]:
        what, fix = " ".join(argv), f"run atm doctor, then rerun `{' '.join(argv)}`"
        done = runner(argv, fix, cwd=repo, env=env, timeout_s=timeout_s)
        if isinstance(done, Err):
            return Result(SOURCE, failure=failed(SOURCE, what, done.error, fix, kind=True))
        try:
            value = json.loads(done.value.stdout or "[]")
        except ValueError as error:
            return Result(SOURCE, failure=Failure(SOURCE, f"{what}: invalid JSON ({error})", fix))
        if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
            return Result(SOURCE, failure=Failure(SOURCE, f"{what}: expected a JSON array of objects", fix))
        if argv is task_argv and any(not row.get("task_id") for row in value):
            error = "atm task list: every task row must have task_id"
            return Result(SOURCE, failure=Failure(SOURCE, error, "run atm doctor, then rerun"))
        found.append(value)
    cron = "running" if any(row.get("active") for rows in found[1:] for row in rows) else "stopped"
    return Result(SOURCE, {"tasks": found[0], "cron": cron})
