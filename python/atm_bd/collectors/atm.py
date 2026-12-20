"""ATM collector: the phase's task rows and whether its cron schedules run. The phase file's team and lead
decide every atm call (REQ-ABD-0091), never the caller's ATM_TEAM or ATM_IDENTITY."""

from __future__ import annotations

from pathlib import Path

from atm_bd.collectors import Fail, Result, json_rows
from atm_bd.orchestration import command

SOURCE = "atm"


def collect(phase: str, team: str, lead: str, repo: Path, runner=command.run, timeout_s: int = 10) -> Result:
    options = {"cwd": repo, "env": command.repo_env(ATM_IDENTITY=lead, ATM_TEAM=team), "timeout_s": timeout_s}
    fix = "run atm doctor, then rerun"
    try:
        tasks = json_rows(
            runner,
            SOURCE,
            ["atm", "task", "list", "--all", "--json", "--team", team, "--as", lead],
            fix,
            "task_id",
            **options,
        )
        cron = [
            row
            for key in (phase, f"{phase}-queues")
            for row in json_rows(runner, SOURCE, ["atm", "cron", "list", "--phase", key, "--json"], fix, **options)
        ]
    except Fail as fail:
        return Result(SOURCE, failure=fail.failure)
    return Result(SOURCE, {"tasks": tasks, "cron": "running" if any(row.get("active") for row in cron) else "stopped"})
