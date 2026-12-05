"""Cron facts adapted from atm-bd-orchestration 9ab8be4 collect/{atm,beads,provider}."""

from __future__ import annotations

import json
import subprocess
import time
import tomllib
from pathlib import Path

from atm_bd_types import (
    CheckState,
    ErrorId,
    Params,
    PhaseFacts,
    Refusal,
    StackFact,
    Stage,
    TaskFact,
    TaskState,
    TopChecks,
)
from atm_bd_types._native import stack_of

from atm_bd import bead as make_bead
from atm_bd.beads import BdCli
from atm_bd.cron_errors import CronFailure, start_failure


def _command(args: list[str], repo: Path) -> str:
    result = subprocess.run(args, cwd=repo, capture_output=True, text=True, check=False, timeout=8)
    if result.returncode:
        raise ValueError(f"{' '.join(args[:3])}: {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout


def load_params(skill: Path) -> Params:
    path = skill / "policy.toml"
    try:
        with path.open("rb") as source:
            values = tomllib.load(source)["params"]
        if not isinstance(values, dict) or any(type(value) not in (str, int) for value in values.values()):
            raise ValueError("params must be strings or integers")
        return Params(list(values.items()))
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise CronFailure(
            Refusal(ErrorId.POLICY_BAD_PARAMS, path=str(path), reason=str(error)),
            f"Fix {path} so params contains only strings or integers, then retry.",
        ) from error


def collect_tasks(repo: Path, beads: list, team: str) -> list[TaskFact]:
    try:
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


def _scoped_beads(beads: list, ids: set[str]) -> list:
    """Discard outside beads and links before exposing facts to any profile."""
    return [
        make_bead(
            item.id,
            item.status,
            item.stage,
            item.assignee,
            open_blockers=[value for value in item.open_blockers if value in ids],
            blocks_ids=[value for value in item.blocks_ids if value in ids],
            branch=item.branch,
            stack_bead=item.stack_bead if item.stack_bead in ids else None,
            sprint=item.sprint if item.sprint in ids else None,
            phase=item.phase,
            checked_bead=item.checked_bead if item.checked_bead in ids else None,
            stack=item.stack,
        )
        for item in beads
        if item.id in ids
    ]


def collect(phase: str, phase_file, store, repo: Path) -> tuple[PhaseFacts, Refusal | None]:
    team = phase_file.key("team")
    if not team:
        raise CronFailure(
            Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="phase file has no team"),
            "Set team in the phase file, then retry.",
        )
    root = phase_file.key("root")
    if not isinstance(root, str) or not root:
        raise CronFailure(
            Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="missing plugin.root"),
            "Set plugin.root in the phase file, then retry.",
        )
    tree = BdCli(repo, phase).phase_tree(root)
    if isinstance(tree, Refusal):
        raise CronFailure(tree, "Check the phase bead hierarchy and retry.")
    ids = {root, *(item.id for item in tree)}
    scoped_reader = getattr(store, "list_scoped", None)
    beads = scoped_reader(phase, ids) if scoped_reader is not None else store.list(phase)
    if isinstance(beads, Refusal):
        raise CronFailure(beads, "Check the beads cache and phase configuration, then retry.")
    beads = _scoped_beads(beads, ids)
    tasks = collect_tasks(repo, beads, team)
    try:
        stack = collect_stack(beads, phase_file)
    except (ValueError, TypeError) as error:
        raise CronFailure(
            Refusal(ErrorId.PHASE_CONFIG_INVALID, cause=str(error)),
            "Fix the stack ledger and set top-level integration_branch in the phase file, then retry.",
        ) from error
    ci_error = None
    try:
        checks = collect_checks(repo, phase_file, stack)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as error:
        checks = None
        ci_error = Refusal(ErrorId.GIT_UNAVAILABLE, reason=str(error))
    return PhaseFacts(
        phase, int(time.time()), phase_file, tasks=tasks, beads=beads, stack=stack, top_checks=checks
    ), ci_error
