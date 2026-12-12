"""Cron facts adapted from atm-bd-orchestration 9ab8be4 collect/{atm,beads,provider}."""

from __future__ import annotations

import json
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
)

from atm_bd.cron_errors import CronFailure, start_failure


def _command(args: list[str], repo: Path, *, timeout: float | None = 8) -> str:
    result = subprocess.run(args, cwd=repo, capture_output=True, text=True, check=False, timeout=timeout)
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


def close_parents(phase: str, profile_root: Path, deadline: float | None = None) -> list[str]:
    with (profile_root / "profile.toml").open("rb") as source:
        close_types = tomllib.load(source).get("close_types", [])

    def bd(args: list[str]) -> str:
        cmd = ["bd", *args]
        try:
            return _command(cmd, Path.cwd(), timeout=_timeout_for(cmd, deadline))
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            line = shlex.join(cmd)
            raise CronFailure(
                Refusal(ErrorId.PHASE_BEADS_INVALID, phase=phase),
                formatted=f"bd command failed: {line}: {error}. Run `{line}` in the repo; "
                "check bd is on PATH and the phase beads db opens.",
            ) from error

    rows = json.loads(bd(["list", "-l", f"phase-{phase}", "--exclude-label", "anchor", "--all", "-n", "0", "--json"]))
    children: dict[str, list[dict]] = {}
    by_id = {row["id"]: row for row in rows}
    blocker_status: dict[str, str | None] = {}

    def has_open_blocker(row: dict) -> bool:
        dependencies = row.get("dependencies", [])
        if not isinstance(dependencies, list):
            return False
        for dependency in dependencies:
            if not isinstance(dependency, dict) or dependency.get("type") != "blocks":
                continue
            blocker_id = dependency.get("depends_on_id")
            if not isinstance(blocker_id, str) or not blocker_id:
                return True
            blocker = by_id.get(blocker_id)
            if blocker is not None:
                status = blocker.get("status")
            elif blocker_id not in blocker_status:
                shown = json.loads(bd(["show", blocker_id, "--json"]))
                if isinstance(shown, list):
                    blocker_status[blocker_id] = next(
                        (
                            item.get("status")
                            for item in shown
                            if isinstance(item, dict) and item.get("id") == blocker_id
                        ),
                        None,
                    )
                elif isinstance(shown, dict):
                    blocker_status[blocker_id] = shown.get("status")
                else:
                    blocker_status[blocker_id] = None
                status = blocker_status[blocker_id]
            else:
                status = blocker_status[blocker_id]
            if status != "closed":
                return True
        return False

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
            and not has_open_blocker(row)
        ]
        if not ready:
            return closed
        for row in sorted(ready, key=lambda item: item["id"]):
            bd(["close", row["id"], "--reason", "children closed", "--json"])
            row["status"] = "closed"
            closed.append(row["id"])


def _atm(args, deadline):
    cmd = ["atm", *args]
    try:
        return json.loads(_command(cmd, Path.cwd(), timeout=_timeout_for(cmd, deadline)))
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        line = shlex.join(cmd)
        raise CronFailure(
            Refusal(ErrorId.ATM_UNAVAILABLE, reason=str(error)),
            formatted=f"atm command failed: {line}: {error}. Run `{line}` in the repo; "
            "check atm is on PATH and the team is available.",
        ) from error


def _roster(team: str, deadline: float | None = None):
    return _atm(["members", "--team", team, "--json"], deadline)["members"]


def members_with_role(team: str, role: str) -> list[str]:
    names = [member["name"] for member in _roster(team) if member.get("agent_type") == role and member.get("name")]
    if not names:
        raise CronFailure(
            Refusal(ErrorId.ATM_UNAVAILABLE),
            formatted=(f"ATM_UNAVAILABLE: no member with role {role} on team {team}; add a member with role {role}."),
        )
    return names


def assign_actions(envelope, beads, template_root, assigned_by, extra_values=None, deadline: float | None = None):
    team = envelope["team"]

    tasks = _atm(["task", "list", "--all", "--team", team, "--json"], deadline)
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
    for bead in sorted(beads, key=lambda item: (item.get("priority", 0), item["id"])):
        try:
            agent = bead.get("assignee")
            template = (bead.get("metadata") or {}).get("template")
            if not agent:
                continue
            if not template:
                skips.append({"kind": "error", "body": f"skipped {bead['id']}: no template"})
                continue
            path = (root / template).resolve()
            if not path.is_relative_to(root):
                skips.append({"kind": "error", "body": f"skipped {bead['id']}: template is outside template_root"})
                continue
            if not path.is_file():
                skips.append({"kind": "error", "body": f"skipped {bead['id']}: template not found: {template}"})
                continue
            if agent not in aliases:
                skips.append({"kind": "error", "body": f"skipped {bead['id']}: {agent} is not on the ATM roster"})
                continue
            if (
                any(task.get("task_id") == bead["id"] for task in opened)
                or sum(aliases.get(task.get("assignee"), task.get("assignee")) == aliases[agent] for task in opened)
                >= caps[aliases[agent]]
            ):
                continue
            values = {**bead.get("metadata", {}), "task_id": bead["id"], "assigned_by": assigned_by}
            if extra_values:
                values.update(extra_values(bead))
            source = {
                "canonical_template_path": str(path),
                "input_defaults": {},
                "canonical_template_root": str(root),
                "var_file_values": {},
                "raw_file_bytes": list(path.read_bytes()),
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
