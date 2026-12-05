"""Cron facts adapted from atm-bd-orchestration 9ab8be4 collect/{atm,beads,provider}."""

from __future__ import annotations

import json
import subprocess
import time
import tomllib
from pathlib import Path

from atm_bd_types import CheckState, Params, PhaseFacts, Refusal, StackFact, Stage, TaskFact, TaskState, TopChecks
from atm_bd_types._native import stack_of


def _command(args: list[str], repo: Path) -> str:
    result = subprocess.run(args, cwd=repo, capture_output=True, text=True, check=False, timeout=8)
    if result.returncode:
        raise ValueError(f"{' '.join(args[:3])}: {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout


def load_params(skill: Path) -> Params:
    with (skill / "policy.toml").open("rb") as source:
        values = tomllib.load(source)["params"]
    if not isinstance(values, dict) or any(type(value) not in (str, int) for value in values.values()):
        raise ValueError("policy.toml params must be strings or integers")
    return Params(list(values.items()))


def collect_tasks(repo: Path, beads: list, team: str) -> list[TaskFact]:
    rows = json.loads(_command(["atm", "task", "list", "--all", "--json", "--team", team], repo))
    if not isinstance(rows, list):
        raise TypeError("atm task list must return an array")
    ids = {bead.id for bead in beads}
    states = {"assigned": TaskState.ASSIGNED, "active": TaskState.ACTIVE, "complete": TaskState.COMPLETE}
    return [
        TaskFact(row["task_id"], row["assignee"], states[row["state"]], row["task_id"])
        for row in rows
        if row.get("team") == team and row["task_id"] in ids
    ]


def collect_stack(beads: list, phase_file):
    candidates = [bead for bead in beads if bead.stage == Stage.STACK]
    if not candidates:
        return None
    if len(candidates) != 1:
        raise ValueError("phase must have at most one stack bead")
    stack = stack_of(candidates[0])
    trunk = phase_file.key("integration_branch")
    if stack is None or not trunk:
        raise ValueError("stack ledger and integration_branch are required")
    return StackFact(candidates[0], stack, trunk, None)


def collect_checks(repo: Path, phase_file, stack):
    if stack is None or not stack.stack.layers:
        return None
    layer = stack.stack.layers[-1]
    name = phase_file.key("repo")
    suffix = ["--repo", name] if name else []
    base = ["gh", "pr", "view", str(layer.pr)]
    head_cmd = [*base, "--json", "headRefOid", "--jq", ".headRefOid", *suffix]
    head = _command(head_cmd, repo).strip()
    if head.lower() != layer.head.lower():
        raise ValueError("pull request head differs from the recorded stack head")
    checks_cmd = [
        *base,
        "--json",
        "statusCheckRollup",
        "--jq",
        "[.statusCheckRollup[] | .conclusion // .state // .status]",
        *suffix,
    ]
    checks = json.loads(_command(checks_cmd, repo))
    if _command(head_cmd, repo).strip().lower() != head.lower():
        raise ValueError("pull request head changed during check collection")
    if not isinstance(checks, list) or any(not isinstance(value, str) for value in checks):
        raise ValueError("provider checks must be an array of strings")
    values = {value.lower() for value in checks}
    failing = {"failure", "error", "cancelled", "timed_out", "action_required"}
    pending = {"pending", "queued", "in_progress", "expected", "waiting", "requested", ""}
    passing = {"success", "neutral", "skipped"}
    if values - failing - pending - passing:
        raise ValueError("provider returned an unknown check state")
    state = (
        CheckState.FAILING
        if values & failing
        else CheckState.PENDING
        if values & pending
        else CheckState.PASSING
        if values
        else CheckState.NONE
    )
    return TopChecks(layer.head, state)


def collect(phase: str, phase_file, store, repo: Path) -> PhaseFacts:
    beads = store.list(phase)
    if isinstance(beads, Refusal):
        raise TypeError(beads.message())
    team = phase_file.key("team")
    if not team:
        raise ValueError("phase file has no team")
    tasks = collect_tasks(repo, beads, team)
    stack = collect_stack(beads, phase_file)
    try:
        checks = collect_checks(repo, phase_file, stack)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        # Core keeps dev and QA work available when CI collection fails; LAND stays held.
        checks = None
    return PhaseFacts(phase, int(time.time()), phase_file, tasks=tasks, stack=stack, top_checks=checks)
