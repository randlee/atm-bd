"""ATM collector: the phase's task rows and whether its cron schedules run. The phase file's team and lead
decide every atm call (REQ-ABD-0091), never the caller's ATM_TEAM or ATM_IDENTITY."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from atm_bd.collectors import Failure, Result
from atm_bd.orchestration import command
from atm_bd.orchestration.result import Err

SOURCE = "atm"


class _Fail(Exception):
    pass


def collect(phase: str, team: str, lead: str, repo: Path, runner=command.run, timeout_s: int = 10) -> Result:
    env = command.repo_env(ATM_IDENTITY=lead, ATM_TEAM=team)

    def rows(argv: list[str]) -> list[dict[str, Any]]:
        fix = f"run atm doctor, then rerun `{' '.join(argv)}`"
        done = runner(argv, fix, cwd=repo, env=env, timeout_s=timeout_s)
        if isinstance(done, Err):
            raise _Fail(f"{' '.join(argv)}: {done.error.kind} {getattr(done.error, 'stderr', '')}".strip(), fix)
        try:
            value = json.loads(done.value.stdout or "[]")
        except ValueError as error:
            raise _Fail(f"{' '.join(argv)}: invalid JSON ({error})", fix) from error
        if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
            raise _Fail(f"{' '.join(argv)}: expected a JSON array of objects", fix)
        return value

    try:
        tasks = rows(["atm", "task", "list", "--all", "--json", "--team", team, "--as", lead])
        if any(not row.get("task_id") for row in tasks):
            raise _Fail("atm task list: every task row must have task_id", "run atm doctor, then rerun")
        cron = [
            row for key in (phase, f"{phase}-queues") for row in rows(["atm", "cron", "list", "--phase", key, "--json"])
        ]
    except _Fail as failure:
        return Result(SOURCE, failure=Failure(SOURCE, *failure.args))
    return Result(SOURCE, {"tasks": tasks, "cron": "running" if any(row.get("active") for row in cron) else "stopped"})
