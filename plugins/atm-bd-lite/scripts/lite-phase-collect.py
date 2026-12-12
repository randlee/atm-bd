#!/usr/bin/env python3
"""Collect phase beads, task events, and cron warnings into phase.json."""

# fmt: off
import argparse
import datetime as dt
import json
import os
import re
import subprocess
from pathlib import Path


def read_json(*args):
    result = subprocess.run(args, capture_output=True, text=True, check=False)
    if result.returncode:
        raise SystemExit(f"{' '.join(args)}: {result.stderr.strip()}")
    return json.loads(result.stdout or "null")


def rows(value, key):
    return value if isinstance(value, list) else value.get(key, []) if isinstance(value, dict) else []


def labels(bead):
    return bead.get("labels") or []


def stage(bead):
    return next((x[6:] for x in labels(bead) if x.startswith("stage:")), "other")


def history(bead_id):
    events = read_json("bd", "history", bead_id, "--events", "--json")
    state, assignee, result = "open", None, []
    for event in sorted(rows(events, "events"), key=lambda x: x.get("created_at", "")):
        event_type = event.get("event_type")
        try:
            update = json.loads(event.get("new_value") or "{}")
        except json.JSONDecodeError:
            update = {}
        before = state, assignee
        state = "closed" if event_type == "closed" else update.get("status", state)
        assignee = update.get("assignee", assignee)
        if (state, assignee) != before:
            result.append({"at": event.get("created_at"), "status": state, "assignee": assignee})
    return result


def role(agent, roster):
    value = str(agent or "").casefold()
    member = roster.get(value) or roster.get(value.split("@", 1)[0]) or {}
    kind = str(member.get("agent_type", "")).casefold()
    if kind in {"lead", "phase-lead", "phase_lead"} or value in {"lead", "phase-lead"}:
        return "phase-lead"
    known = {"architect", "dev", "qa", "sanity"}
    return kind if kind in known else value if value in known else "other"


def warnings(phase):
    path = Path.home() / ".atm/logs/atm.log.jsonl"
    found = []
    if not path.is_file():
        return found
    token = re.compile(rf"(?:phase[-:]){re.escape(phase)}(?:\W|$)", re.IGNORECASE)
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        fields = record.get("fields") or {}
        text = str(fields.get("cron_diagnostic") or fields.get("reason") or record.get("message") or "")
        code = str(fields.get("code") or "")
        action = str(fields.get("action") or "")
        phase_value = str(fields.get("phase") or "")
        failed = code == "CRON_FAILED" or "CRON_FAILED" in text
        skipped = "skip" in (action + code + text).casefold()
        phase_match = phase_value in {phase, f"phase-{phase}", f"phase:{phase}"} or token.search(json.dumps(record))
        if (failed or skipped) and phase_match:
            found.append({
                "at": record.get("timestamp"),
                "code": code or ("CRON_FAILED" if failed else "CRON_SKIP"),
                "text": text or code,
            })
    return found


def main():
    parser = argparse.ArgumentParser()
    for key in ("phase", "team", "root"):
        parser.add_argument(f"--{key}", required=True)
    parser.add_argument("--out", default="phase.json")
    args = parser.parse_args()
    beads = rows(read_json("bd", "list", "--all", "--flat", "--json", "--limit", "0"), "issues")
    by_id = {b["id"]: b for b in beads}
    if args.root not in by_id:
        raise SystemExit(f"phase root bead {args.root!r} was not returned by bd list")

    def in_phase(bead_id):
        while bead_id in by_id:
            if bead_id == args.root:
                return True
            bead_id = by_id[bead_id].get("parent")
        return False

    scoped = {i for i in by_id if in_phase(i)}
    selected = [by_id[i] for i in scoped]
    children = {i: sorted(b["id"] for b in selected if b.get("parent") == i) for i in scoped}
    task_beads = {
        b["id"]: b for b in selected
        if b["id"] not in {args.root, f"{args.root}.stack"}
        and stage(b) not in {"other", "sprint", "stack", "phase", "phase-root", "root"}
    }
    sprint_ids = {
        b.get("parent") for b in task_beads.values()
        if stage(b) in {"dev", "qa"} and b.get("parent") in scoped
    }
    sprints = [
        {"id": b["id"], "title": b.get("title", ""), "description": b.get("description", ""),
         "status": b.get("status", ""), "created_at": b.get("created_at"),
         "closed_at": b.get("closed_at"), "children": children.get(b["id"], [])}
        for b in sorted((by_id[i] for i in sprint_ids), key=lambda x: x["id"])
    ]
    histories = {i: history(i) for i in sorted(scoped)}
    out_beads = {
        i: {"title": b.get("title", ""), "description": b.get("description", ""),
            "status": b.get("status", ""), "type": b.get("issue_type", ""), "labels": labels(b),
            "claimed_by": b.get("assignee"), "history": histories[i]}
        for i, b in sorted((i, by_id[i]) for i in scoped)
    }
    task_data = read_json("atm", "task", "history", "--team", args.team, "--events", "--json", "--limit", "10000")
    task_rows, events = rows(task_data, "tasks"), rows(task_data, "events")
    members = rows(read_json("atm", "members", "--team", args.team, "--json"), "members")
    roster = {str(k).casefold(): m for m in members for k in (m.get("agent_id"), m.get("alias"), m.get("name")) if k}
    event_groups = {}
    for event in events:
        event_groups.setdefault(event.get("task_id"), []).append(event)
    tasks = []
    for task in task_rows:
        task_id = task.get("task_id")
        bead = task_beads.get(task_id)
        if not bead:
            continue
        ev = sorted(event_groups.get(task_id, []), key=lambda x: x.get("at", ""))
        agent = task.get("assignee") or bead.get("assignee")
        parent = bead.get("parent")
        while parent and parent not in sprint_ids:
            parent = by_id.get(parent, {}).get("parent")
        assigned = task.get("assigned_at") or next((e.get("at") for e in ev if e.get("event") == "assigned"), None)
        started = task.get("started_at") or next((e.get("at") for e in ev if e.get("event") == "started"), None)
        closed = task.get("closed_at") or next((e.get("at") for e in reversed(ev) if e.get("event") == "closed"), None)
        assigner = task.get("assigner") or next(
            (e.get("actor", {}).get("member") for e in ev if e.get("event") in {"assigned", "reassigned"}), None
        )
        tasks.append({
            "task_id": task_id, "bead_id": bead["id"], "sprint_id": parent,
            "type": stage(bead), "agent": agent, "role": role(agent, roster),
            "assigner": assigner, "assigned_at": assigned, "started_at": started,
            "closed_at": closed, "outcome": task.get("outcome"),
        })
    tasks.sort(key=lambda x: (x.get("assigned_at") or "", x["task_id"]))
    discrepancies, tasks_by_bead = [], {}

    def add(kind, bead_id, task_id, detail):
        discrepancies.append({"kind": kind, "bead_id": bead_id, "task_id": task_id, "detail": detail})

    for task in tasks:
        bead_id, task_id = task["bead_id"], task["task_id"]
        tasks_by_bead.setdefault(bead_id, []).append(task)
        bead = by_id[bead_id]
        if task["closed_at"] and bead.get("status") != "closed":
            add("task-closed-bead-open", bead_id, task_id, bead.get("status", ""))
        if task["assigned_at"] and not task["started_at"]:
            add("task-never-started", bead_id, task_id, "task has no start event")
        claimed = str(bead.get("assignee") or "").split("@", 1)[0].casefold()
        agent = str(task.get("agent") or "").split("@", 1)[0].casefold()
        if claimed and agent and claimed != agent:
            add("claim-agent-mismatch", bead_id, task_id,
                f"claimed by {bead.get('assignee')}; task agent {task.get('agent')}")
    for bead_id, bead in task_beads.items():
        if bead.get("status") == "closed" and not any(t["closed_at"] for t in tasks_by_bead.get(bead_id, [])):
            add("bead-closed-no-task-close", bead_id, bead_id, "bead is closed without a task close")
    for sprint in sprints:
        opened = ([i for i in sprint["children"] if by_id[i].get("status") != "closed"]
                  if sprint["status"] == "closed" else [])
        if opened:
            add("sprint-closed-child-open", sprint["id"], "", ", ".join(opened))
    active = set()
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
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    generated = dt.datetime.fromtimestamp(int(epoch), dt.UTC) if epoch else dt.datetime.now(dt.UTC)
    result = {
        "phase": args.phase, "team": args.team, "root": args.root,
        "generated_at": generated.isoformat().replace("+00:00", "Z"),
        "sprints": sprints, "tasks": tasks, "beads": out_beads,
        "discrepancies": discrepancies, "warnings": warnings(args.phase),
    }
    target = Path(args.out)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
# fmt: on
