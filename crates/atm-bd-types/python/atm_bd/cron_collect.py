"""Cron facts adapted from atm-bd-orchestration 9ab8be4 collect/{atm,beads,provider}."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import time
import tomllib
from pathlib import Path

from atm_bd_types import (
    ErrorId,
    Refusal,
    TaskFact,
    TaskState,
    same_agent,
)

from atm_bd.bd import Bd
from atm_bd.cron_errors import CronFailure, start_failure


def resolve_template(root: Path, template: str) -> Path | None:
    root = Path(root).resolve()
    path = (root / template).resolve()
    return path if path.is_relative_to(root) else None


def _command(args: list[str], repo: Path, *, timeout: float | None = 8, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(args, cwd=repo, capture_output=True, text=True, check=False, timeout=timeout, env=env)
    if result.returncode:
        raise ValueError(f"{' '.join(args[:3])}: {result.stderr.strip() or result.stdout.strip()}")
    return result.stdout


def _timeout_for(args: list[str], deadline: float | None) -> float | None:
    if deadline is None:
        return None
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise subprocess.TimeoutExpired(args, 0)
    return remaining


def ready_beads(rows):
    valid, errors = [], []
    for row in rows:
        try:
            if not isinstance(row, dict) or not isinstance(row.get("id"), str):
                raise TypeError("missing bead id")
            if not isinstance(row.get("labels") or [], list) or not isinstance(row.get("dependencies") or [], list):
                raise TypeError("labels and dependencies must be lists")
            if row.get("parent") is not None and not isinstance(row["parent"], str):
                raise TypeError("parent must be a bead id")
            if any(
                not isinstance(item, dict)
                or (item.get("type") == "blocks" and not isinstance(item.get("depends_on_id"), str))
                for item in row.get("dependencies") or []
            ):
                raise ValueError("invalid dependency")
            valid.append(row)
        except (ValueError, TypeError) as error:
            errors.append(
                {
                    "kind": "error",
                    "body": f"skipped {row.get('id', '<unknown>') if isinstance(row, dict) else '<unknown>'}: {error}",
                }
            )
    by_id = {row["id"]: row for row in valid}

    def unblocked(row):
        seen = set()
        while row and row["id"] not in seen:
            seen.add(row["id"])
            if any(
                d.get("type") == "blocks" and by_id.get(d.get("depends_on_id"), {}).get("status") != "closed"
                for d in row.get("dependencies") or []
            ):
                return False
            row = by_id.get(row.get("parent"))
        return True

    ready = [
        row
        for row in valid
        if row.get("status") == "open" and "anchor" not in (row.get("labels") or []) and unblocked(row)
    ]
    return ready, valid, errors


def close_parents(rows, profile_root: Path, deadline: float | None = None) -> tuple[list[str], list[dict[str, str]]]:
    with (profile_root / "profile.toml").open("rb") as source:
        close_types = tomllib.load(source).get("close_types", [])
    bd = Bd(Path.cwd(), deadline=deadline)
    by_id = {row["id"]: row for row in rows}
    children: dict[str, list[dict]] = {}
    for row in rows:
        if parent := row.get("parent"):
            children.setdefault(parent, []).append(row)
    closed, failed, errors = [], set(), []
    while True:
        ready = [
            row
            for row in rows
            if row["id"] in children
            and row["id"] not in failed
            and row.get("issue_type") in close_types
            and not row.get("assignee")
            and row.get("status") != "closed"
            and all(child.get("status") == "closed" for child in children[row["id"]])
            and not any(
                d.get("type") == "blocks" and by_id.get(d.get("depends_on_id"), {}).get("status") != "closed"
                for d in row.get("dependencies") or []
            )
        ]
        if not ready:
            return closed, errors
        for row in sorted(ready, key=lambda item: item["id"]):
            try:
                bd.close(row["id"])
                row["status"] = "closed"
                closed.append(row["id"])
            except CronFailure as error:
                failed.add(row["id"])
                errors.append({"kind": "error", "body": f"skipped {row['id']}: {error.message()}"})


def _atm(args, deadline, *, identity=None, team=None):
    cmd = ["atm", *args]
    env = None
    if identity is not None or team is not None:
        env = os.environ.copy()
        if identity is not None:
            env["ATM_IDENTITY"] = identity
        if team is not None:
            env["ATM_TEAM"] = team
    try:
        timeout = _timeout_for(cmd, deadline)
        result = _command(cmd, Path.cwd(), timeout=timeout, env=env)
        return json.loads(result)
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        line = shlex.join(cmd)
        raise CronFailure(
            Refusal(ErrorId.ATM_UNAVAILABLE, reason=str(error)),
            formatted=f"atm command failed: {line}: {error}. Run `{line}` in the repo; "
            "check atm is on PATH and the team is available.",
        ) from error


def _roster(team: str, deadline: float | None = None):
    return _atm(["members", "--team", team, "--json"], deadline)["members"]


def assign_actions(
    envelope, beads, template_root, assigned_by, extra_values=None, deadline: float | None = None, *, tasks=None
):
    team = envelope["team"]

    tasks = _atm(["task", "list", "--all", "--team", team, "--json"], deadline) if tasks is None else tasks
    members = _roster(team, deadline)
    opened = [task for task in tasks if task.get("state", "").lower() in ("assigned", "active")]
    caps, aliases = {}, {}
    for member in members:
        extra = member.get("extra")
        limit = extra.get("max_tasks", 1) if isinstance(extra, dict) else 1
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            limit = 1
        name = member.get("name") or member.get("alias")
        for alias in (member.get("name"), member.get("alias")):
            if alias:
                aliases[alias] = name
                caps[name] = 2 * limit
    actions, skips = [], []
    root = Path(template_root).resolve()
    for bead in beads:
        try:
            agent = bead.get("assignee")
            template = (bead.get("metadata") or {}).get("template")
            if not agent:
                continue
            if not template:
                skips.append({"kind": "error", "body": f"skipped {bead['id']}: no template"})
                continue
            path = resolve_template(root, template)
            if path is None:
                skips.append({"kind": "error", "body": f"skipped {bead['id']}: template is outside template_root"})
                continue
            if not path.is_file():
                skips.append({"kind": "error", "body": f"skipped {bead['id']}: template not found: {template}"})
                continue
            member = aliases.get(agent)
            if member is None:
                candidate = agent.rsplit("@", 1)[0]
                if candidate in aliases and same_agent(candidate, agent, team, team):
                    member = aliases[candidate]
            if member is None:
                skips.append({"kind": "error", "body": f"skipped {bead['id']}: {agent} is not on the ATM roster"})
                continue
            if any(task.get("task_id") == bead["id"] for task in opened):
                continue
            target = agent if "@" in agent else member
            active = [
                task
                for task in opened
                if same_agent(aliases.get(task.get("assignee"), task.get("assignee")), target, team, team)
            ]
            if len(active) >= caps[member]:
                continue
            values = {**bead.get("metadata", {}), "task_id": bead["id"], "assigned_by": assigned_by}
            if extra_values:
                values.update(extra_values(bead))
            raw = path.read_bytes()
            source = {
                "canonical_template_path": str(path),
                "input_defaults": {},
                "canonical_template_root": str(root),
                "var_file_values": {},
                "raw_file_bytes": list(raw),
                "environment_values": {},
                "explicit_values": values,
            }
            caller = envelope["caller"]["identity"]
            request = {
                "home_dir": str(Path.home()),
                "current_dir": str(Path.cwd()),
                "caller_identity": caller,
                "caller_team": team,
                "to": {"agent": agent, "team": team},
                "task_id": bead["id"],
                "requires_ack": False,
                "dry_run": False,
                "nudge_mode": "deferred",
                "message_source": {"Template": source},
            }
            actions.append({"command": "task.assign", "as": caller, "request": request})
            opened.append({"task_id": bead["id"], "assignee": agent, "state": "assigned"})
        except Exception as error:  # noqa: BLE001 - one bad bead must not stop the tick
            skips.append({"kind": "error", "body": f"skipped {bead['id']}: {error}"})
    return actions, skips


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
