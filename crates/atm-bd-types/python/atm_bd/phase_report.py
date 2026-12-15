"""Collect phase data from beads, ATM tasks, discrepancies, and warnings into phase.json."""
# pyright: strict

from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

Row = dict[str, Any]


class CollectError(RuntimeError):
    """A command the collector needs failed; carries the reason and the fix."""

    def __init__(self, reason: str, remedy: str) -> None:
        super().__init__(f"{reason} (remedy: {remedy})")
        self.reason, self.remedy = reason, remedy


from .bd import Bd, apply_status_history, blocked_hours


def read_json(*args: str, cwd: Path | None = None) -> Any:
    result = subprocess.run(args, capture_output=True, text=True, check=False, cwd=cwd)
    if result.returncode:
        raise CollectError(
            f"{' '.join(args)}: {result.stderr.strip()}", f"run `{' '.join(args)}` by hand and fix the error it reports"
        )
    return json.loads(result.stdout or "null")


def rows(value: Any, key: str) -> list[Row]:
    return value if isinstance(value, list) else value.get(key, []) if isinstance(value, dict) else []  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]


def labels(bead: Row) -> list[str]:
    return bead.get("labels") or []


def stage(bead: Row) -> str:
    return next((x[6:] for x in labels(bead) if x.startswith("stage:")), "other")


def load_beads(beads_dir: Path, phase: str) -> dict[str, Row]:
    return {b["id"]: b for b in rows(Bd(beads_dir).phase(phase, include_closed=True), "issues")}


def role(agent: str | None, roster: dict[str, Row]) -> str:
    value = str(agent or "").casefold()
    member = roster.get(value) or roster.get(value.split("@", 1)[0]) or {}
    kind = str(member.get("agent_type", "")).casefold()
    if kind in {"lead", "phase-lead", "phase_lead"} or value in {"lead", "phase-lead"}:
        return "phase-lead"
    known = {"architect", "dev", "qa", "sanity"}
    return kind if kind in known else value if value in known else "other"


def warnings(phase: str) -> list[Row]:
    path = Path.home() / ".atm/logs/atm.log.jsonl"
    found: list[Row] = []
    if not path.is_file():
        return found
    token = re.compile(rf"(?:phase[-:]){re.escape(phase)}(?:\W|$)", re.IGNORECASE)
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            record: Row = json.loads(line)
        except json.JSONDecodeError:
            continue
        fields: Row = record.get("fields") or {}
        text = str(fields.get("cron_diagnostic") or fields.get("reason") or record.get("message") or "")
        code = str(fields.get("code") or "")
        action = str(fields.get("action") or "")
        phase_value = str(fields.get("phase") or "")
        failed = code == "CRON_FAILED" or "CRON_FAILED" in text
        skipped = "skip" in (action + code + text).casefold()
        phase_match = phase_value in {phase, f"phase-{phase}", f"phase:{phase}"} or token.search(json.dumps(record))
        if (failed or skipped) and phase_match:
            found.append(
                {
                    "at": record.get("timestamp"),
                    "code": code or ("CRON_FAILED" if failed else "CRON_SKIP"),
                    "text": text or code,
                }
            )
    return found


def tasks(
    task_rows: list[Row],
    events: list[Row],
    scope: dict[str, Row],
    sprint_of: Callable[[str | None], str | None],
    roster: dict[str, Row],
) -> list[Row]:
    """scope = task beads (stage != other) by id; sprint_of walks a parent id up to its sprint."""
    event_groups: dict[Any, list[Row]] = {}
    for event in events:
        event_groups.setdefault(event.get("task_id"), []).append(event)
    out: list[Row] = []
    for task in task_rows:
        task_id = task.get("task_id")
        bead = scope.get(task_id)  # pyright: ignore[reportArgumentType]
        if not bead:
            continue
        ev = sorted(event_groups.get(task_id, []), key=lambda x: x.get("at", ""))
        agent = task.get("assignee") or bead.get("assignee")
        parent = sprint_of(bead.get("parent"))
        assigned = task.get("assigned_at") or next((e.get("at") for e in ev if e.get("event") == "assigned"), None)
        started = (
            task.get("started_at")
            or next((e.get("at") for e in ev if e.get("event") == "started"), None)
            or bead.get("started_at")
        )
        closed = task.get("closed_at") or next((e.get("at") for e in reversed(ev) if e.get("event") == "closed"), None)
        assigner = task.get("assigner") or next(
            (e.get("actor", {}).get("member") for e in ev if e.get("event") in {"assigned", "reassigned"}), None
        )
        out.append(
            {
                "task_id": task_id,
                "bead_id": bead["id"],
                "sprint_id": parent,
                "type": stage(bead),
                "agent": agent,
                "role": role(agent, roster),
                "assigner": assigner,
                "assigned_at": assigned,
                "started_at": started,
                "closed_at": closed,
                "outcome": task.get("outcome"),
            }
        )
    out.sort(key=lambda x: (x.get("assigned_at") or "", x["task_id"]))
    return out


def discrepancies(
    task_list: list[Row], beads: dict[str, Row], sprints: list[Row], events: list[Row], task_beads: dict[str, Row]
) -> list[Row]:
    found: list[Row] = []
    tasks_by_bead: dict[str, list[Row]] = {}

    def add(kind: str, bead_id: str, task_id: str, detail: str) -> None:
        found.append({"kind": kind, "bead_id": bead_id, "task_id": task_id, "detail": detail})

    for task in task_list:
        bead_id, task_id = task["bead_id"], task["task_id"]
        tasks_by_bead.setdefault(bead_id, []).append(task)
        bead = beads[bead_id]
        if task["closed_at"] and bead.get("status") != "closed":
            add("task-closed-bead-open", bead_id, task_id, bead.get("status", ""))
        if task["assigned_at"] and not task["started_at"]:
            add("task-never-started", bead_id, task_id, "task has no start event")
        claimed = str(bead.get("assignee") or "").split("@", 1)[0].casefold()
        agent = str(task.get("agent") or "").split("@", 1)[0].casefold()
        if claimed and agent and claimed != agent:
            add(
                "claim-agent-mismatch",
                bead_id,
                task_id,
                f"claimed by {bead.get('assignee')}; task agent {task.get('agent')}",
            )
    for bead_id, bead in task_beads.items():
        if bead.get("status") == "closed" and not any(t["closed_at"] for t in tasks_by_bead.get(bead_id, [])):
            add("bead-closed-no-task-close", bead_id, bead_id, "bead is closed without a task close")
    for sprint in sprints:
        opened = (
            [i for i in sprint["children"] if beads[i].get("status") != "closed"]
            if sprint["status"] == "closed"
            else []
        )
        if opened:
            add("sprint-closed-child-open", sprint["id"], "", ", ".join(opened))
    active: set[str] = set()
    for event in sorted(events, key=lambda x: x.get("at", "")):
        task_id = event.get("task_id")
        if task_id not in task_beads:
            continue
        if event.get("event") == "assigned":
            if task_id in active:
                add("dispatch-while-open", task_id, task_id, event.get("at", ""))
            active.add(task_id)
        elif event.get("event") == "closed":
            active.discard(task_id)
    return found


NA = "not recorded"
TRIAGE = ("finding", "call", "fix_bead", "reason", "decided_by")


def gap(kind: str, bead_id: str, detail: str) -> Row:
    return {"kind": kind, "bead_id": bead_id, "task_id": "", "detail": detail}


def ratio(rows: list[Row]) -> Row:
    n, beads, calls = len(rows), len({r["fix_bead"] for r in rows if r["fix_bead"]}), [r["call"] for r in rows]
    counts = (n, n - calls.count(NA), calls.count("fix"), beads, round(n / beads, 2) if beads else NA)
    return dict(zip(("findings", "triaged", "fix_calls", "fix_beads", "per_fix"), counts, strict=True))


def findings(by_id: dict[str, Row], sprints: list[str], sprint_of: Callable[[str | None], str | None]) -> Row:
    """hexide triage[] rows per sprint then phase-end; old beads: call not recorded, close reason, 'fix <id>' bead."""
    out: dict[str, list[Row]] = {i: [] for i in [*sprints, "phase-end"]}
    gaps: list[Row] = []
    for i, b in sorted((i, b) for i, b in by_id.items() if stage(b) == "finding"):
        m: Row = b.get("metadata") or {}
        why: str = b.get("close_reason") or NA
        old = re.match(r"fix\s+(\S+)", why)
        key = str(m.get("sprint_bead") if m.get("sprint_bead") in out else sprint_of(b.get("parent")) or "phase-end")
        fix = m.get("triage_fix_bead") or (old and old[1])
        got = (m.get("triage_call") or NA, fix, m.get("triage_reason") or why, m.get("triage_bead") or NA)
        out[key].append(dict(zip(TRIAGE, (i, *got), strict=True)))
        if b.get("status") == "closed" and not m.get("triage_reason"):
            gaps.append(gap("finding-closed-no-triage-reason", i, f"no triage_reason; {why}"))
    rows: list[Row] = [{"id": k, "triage": v, "ratio": ratio(v)} for k, v in out.items() if v]
    gaps += [
        gap("sprint-one-fix-per-finding", r["id"], "1:1")
        for r in rows
        if 2 < r["ratio"]["findings"] == r["ratio"]["fix_beads"]
    ]
    return {"sections": rows, "ratio": ratio([t for v in out.values() for t in v]), "gaps": gaps}


def deferred(beads: list[Row], tops: set[str]) -> tuple[list[Row], list[Row]]:
    """Deferred sprints and phase children: metadata.deferred_reason, else last notes line, else not recorded."""
    out: list[Row] = []
    gaps: list[Row] = []
    for b in sorted((b for b in beads if b.get("status") == "deferred" and b["id"] in tops), key=lambda b: b["id"]):
        m: Row = b.get("metadata") or {}
        why: str | None = m.get("deferred_reason")
        notes = [n for n in str(b.get("notes") or "").splitlines() if n.strip()]
        out.append({"id": b["id"], "title": b.get("title", ""), "reason": why or (notes or [NA])[-1]})
        gaps += [] if why else [gap("deferred-without-reason", b["id"], "no metadata.deferred_reason")]
    return out, gaps


def collect(beads_dir: Path, team: str, phase: str, root: str) -> Row:
    """Return the phase.json dict: phase, team, root, generated_at, sprints, tasks, beads, discrepancies, warnings."""
    by_id = load_beads(beads_dir, phase)
    if root not in by_id:
        raise CollectError(
            f"phase root bead {root!r} was not returned by bd list", "pass the id of an existing phase root bead"
        )

    def in_phase(bead_id: str | None) -> bool:
        while bead_id in by_id:
            if bead_id == root:
                return True
            bead_id = by_id[bead_id].get("parent")
        return False

    scoped = {i for i in by_id if in_phase(i)}
    selected = [by_id[i] for i in scoped]
    children = {i: sorted(b["id"] for b in selected if b.get("parent") == i) for i in scoped}
    task_beads = {
        b["id"]: b
        for b in selected
        if b["id"] not in {root, f"{root}.stack"}
        and stage(b) not in {"other", "sprint", "stack", "phase", "phase-root", "root"}
    }
    sprint_ids = {
        b.get("parent") for b in task_beads.values() if stage(b) in {"dev", "qa"} and b.get("parent") in scoped
    }
    sprints: list[Row] = [
        {
            "id": b["id"],
            "title": b.get("title", ""),
            "description": b.get("description", ""),
            "status": b.get("status", ""),
            "created_at": b.get("created_at"),
            "closed_at": b.get("closed_at"),
            "children": children.get(b["id"], []),
        }
        for b in sorted((by_id[i] for i in sprint_ids if i), key=lambda x: x["id"])
    ]
    history_rows = rows(Bd(beads_dir).history(sorted(scoped)), "rows")
    apply_status_history(by_id, history_rows)
    for sprint in sprints:
        sprint["blocked_hours"] = blocked_hours(by_id, sprint["id"])
    out_beads = {
        i: {
            "title": b.get("title", ""),
            "description": b.get("description", ""),
            "status": b.get("status", ""),
            "close_reason": b.get("close_reason", ""),
            "type": b.get("issue_type", ""),
            "labels": labels(b),
            "claimed_by": b.get("assignee"),
            "started_at": b.get("started_at"),
            "closed_at": b.get("closed_at"),
            "history": b.get("history", []),
        }
        for i, b in sorted((i, by_id[i]) for i in scoped)
    }
    task_data = read_json("atm", "task", "history", "--team", team, "--events", "--json", "--limit", "10000")
    task_rows, events = rows(task_data, "tasks"), rows(task_data, "events")
    members = rows(read_json("atm", "members", "--team", team, "--json"), "members")
    roster = {str(k).casefold(): m for m in members for k in (m.get("agent_id"), m.get("alias"), m.get("name")) if k}

    def sprint_of(parent: str | None) -> str | None:
        while parent and parent not in sprint_ids:
            parent = by_id.get(parent, {}).get("parent")
        return parent

    task_list = tasks(task_rows, events, task_beads, sprint_of, roster)
    triage = findings(by_id, [s["id"] for s in sprints], sprint_of)
    late, late_gaps = deferred(selected, {i for i in sprint_ids if i} | set(children[root]))
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    generated = dt.datetime.fromtimestamp(int(epoch), dt.UTC) if epoch else dt.datetime.now(dt.UTC)
    return {
        "phase": phase,
        "team": team,
        "root": root,
        "generated_at": generated.isoformat().replace("+00:00", "Z"),
        "sprints": sprints,
        "tasks": task_list,
        "beads": out_beads,
        "discrepancies": discrepancies(task_list, by_id, sprints, events, task_beads) + triage.pop("gaps") + late_gaps,
        "warnings": warnings(phase),
        "findings": triage,
        "deferred": late,
    }
