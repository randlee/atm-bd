"""Cron facts adapted from atm-bd-orchestration 9ab8be4 collect/{atm,beads,provider}."""

from __future__ import annotations

import json
import shlex
import subprocess
import time
import tomllib
from pathlib import Path

import sc_compose
from atm_bd_types import (
    ErrorId,
    Refusal,
    TaskFact,
    TaskState,
)

from atm_bd.bd import Bd, BdError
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

    bd = Bd(Path.cwd(), deadline=deadline)
    rows = bd.phase(phase, include_closed=True)
    children: dict[str, list[dict]] = {}
    by_id = {row["id"]: row for row in rows}
    blocker_ids = {
        dependency["depends_on_id"]
        for row in rows
        for dependency in row.get("dependencies", [])
        if dependency["type"] == "blocks" and dependency["depends_on_id"] not in by_id
    }
    blocker_status = {}
    if blocker_ids:
        shown = bd.show(sorted(blocker_ids))
        blocker_status = {row["id"]: row["status"] for row in shown}

    def has_open_blocker(row: dict) -> bool:
        return any(
            dependency["type"] == "blocks"
            and (
                by_id.get(dependency["depends_on_id"], {}).get("status")
                if dependency["depends_on_id"] in by_id
                else blocker_status.get(dependency["depends_on_id"])
            )
            != "closed"
            for dependency in row.get("dependencies", [])
        )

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
            bd.close(row["id"])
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


def _check_template(raw: bytes, values: dict) -> None:
    # ATM remains the render authority; later failures need https://github.com/randlee/atm-core/issues/2708
    front = sc_compose.parse_template_document(raw.decode("utf-8")).frontmatter

    required = {str(name) for name in front.required_variables if "." not in str(name)} if front else set()
    missing = sorted(required - values.keys() - (front.defaults.keys() if front else set()))
    if missing:
        source = (
            "create_pr in land-assignment or the dev stack block"
            if set(missing) <= {"repo", "pr_number", "branch", "commit"}
            else "the producing step"
        )
        raise ValueError(
            f"TEMPLATE_RENDER_FAILED missing {', '.join(sorted(missing))}; written by {source}. Remedy: run that step, or bd update {values['task_id']} --metadata ..."
        )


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
    stale = None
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
            if any(task.get("task_id") == bead["id"] for task in opened):
                continue
            active = [
                task for task in opened if aliases.get(task.get("assignee"), task.get("assignee")) == aliases[agent]
            ]
            if len(active) >= caps[aliases[agent]]:
                if stale is None:
                    try:
                        stale = {
                            row["id"]
                            for row in Bd(Path.cwd(), deadline=deadline).ids([t["task_id"] for t in opened])
                            if row.get("status") == "closed"
                        }
                    except (BdError, KeyError, TypeError, ValueError):
                        stale = set()
                ids = [t["task_id"] for t in active if t.get("task_id") in stale]
                skips.append(
                    {
                        "kind": "error",
                        "body": f"CAPACITY_EXCEEDED: skipped {bead['id']}: {agent} has {len(active)}/{caps[aliases[agent]]} open tasks; stale task ids: {', '.join(ids) or 'none identified'}. Close stale ATM tasks, or finish an open task, then retry.",
                    }
                )
                continue
            values = {**bead.get("metadata", {}), "task_id": bead["id"], "assigned_by": assigned_by}
            if extra_values:
                values.update(extra_values(bead))
            raw = path.read_bytes()
            _check_template(raw, values)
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
