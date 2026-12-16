#!/bin/sh
set -eu
here=$(cd "$(dirname "$0")" && pwd)
input=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
out=$2
mkdir -p "$out"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
"${PYTHON:-python3}" - "$input" "$tmp" <<'PY'
import datetime as dt
import json
import re
import sys
from pathlib import Path

source, target = map(Path, sys.argv[1:])
data = json.loads(source.read_text(encoding="utf-8"))
stamp = dt.datetime.fromisoformat(data["generated_at"].replace("Z", "+00:00"))


def time(value):
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def slug(value):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", value)


def position(start, end, low, span):
    if not start or not end:
        return 0.0, 0.0
    left = max(0.0, (start - low).total_seconds() * 100 / span)
    width = max(0.5, (end - start).total_seconds() * 100 / span)
    return round(min(left, 100), 2), round(min(width, 100 - min(left, 100)), 2)


tasks = data["tasks"]
sprints = data["sprints"]
times = [time(t.get("assigned_at")) for t in tasks] + [time(s.get("created_at")) for s in sprints]
ends = [time(t.get("closed_at")) or stamp for t in tasks] + [time(s.get("closed_at")) or stamp for s in sprints]
valid = [x for x in times + ends if x]
low, high = (min(valid), max(valid)) if valid else (stamp, stamp + dt.timedelta(seconds=1))
span = max(1.0, (high - low).total_seconds())
base = {"phase": data["phase"], "team": data["team"], "generated_at": data["generated_at"]}
phase_sprints = []
for sprint in sprints:
    related = [t for t in tasks if t.get("sprint_id") == sprint["id"]]
    start = min((time(t.get("assigned_at")) for t in related if time(t.get("assigned_at"))), default=time(sprint.get("created_at")))
    end = time(sprint.get("closed_at")) or stamp
    left, width = position(start, end, low, span)
    phase_sprints.append({**sprint, "left": left, "width": width, "href": f"sprint-{slug(sprint['id'])}.html"})
phase_context = {**base, "triage": data["findings"]["sections"], "triage_ratio": data["findings"]["ratio"], "sprints": phase_sprints, "discrepancies": data["discrepancies"], "warnings": data["warnings"], "deferred": data["deferred"], "cancelled": [{"id": k, "reason": v.get("close_reason")} for k, v in data["beads"].items() if (v.get("close_reason") or "").startswith("Cancelled: ")]}
(target / "phase-view.json").write_text(json.dumps(phase_context), encoding="utf-8")
role_order = {name: index for index, name in enumerate(("phase-lead", "architect", "dev", "qa", "sanity"))}
colors = {"dev", "qa", "fix", "land", "review", "audit", "triage", "sanity"}


def report_context(selected, title, back):
    groups = {}
    for task in selected:
        agent = task.get("agent") or "unassigned"
        role = task.get("role") or "other"
        groups.setdefault((agent, role), []).append(task)
    keys = sorted(groups, key=lambda row: (role_order.get(row[1], 5), row[1], row[0].casefold()))
    rows = []
    for agent, role in keys:
        bars = []
        for task in groups[(agent, role)]:
            start = time(task.get("assigned_at"))
            end = time(task.get("closed_at")) or stamp
            left, width = position(start, end, low, span)
            duration = max(1.0, (end - start).total_seconds()) if start else 1.0
            started = time(task.get("started_at"))
            mark = round(max(0.0, min(100.0, (started - start).total_seconds() * 100 / duration)), 2) if started and start else None
            bead = data["beads"].get(task["bead_id"], {})
            sprint = task.get("sprint_id") or "phase"
            tooltip = "\n".join((bead.get("title", ""), bead.get("description", ""), f"Status: {bead.get('status', '')}", f"Outcome: {task.get('outcome') or ''}"))
            bars.append({**task, "left": left, "width": width, "started_mark": mark, "visual_type": task.get("type") if task.get("type") in colors else "other", "tooltip": tooltip, "label": f"{sprint} · {task['bead_id']}"})
        rows.append({"agent": agent, "role": role, "tasks": bars})
    return {**base, "title": title, "back": back, "rows": rows, "discrepancies": data["discrepancies"]}


all_context = report_context(tasks, f"Phase {data['phase']} · all sprints", "index.html")
(target / "all-view.json").write_text(json.dumps(all_context), encoding="utf-8")
for sprint in sprints:
    selected = [t for t in tasks if t.get("sprint_id") == sprint["id"]]
    context = report_context(selected, f"Sprint {sprint['id']}", "index.html")
    context["discrepancies"] = [d for d in data["discrepancies"] if d.get("bead_id") == sprint["id"] or d.get("bead_id") in sprint["children"]]
    (target / f"view-{slug(sprint['id'])}.json").write_text(json.dumps(context), encoding="utf-8")
PY
(cd "$tmp" && sc-compose render --root "$here" --strict --check-render --file "$here/lite-phase-report.html.j2" --var-file phase-view.json --output "$out/index.html")
(cd "$tmp" && sc-compose render --root "$here" --strict --check-render --file "$here/lite-sprint-report.html.j2" --var-file all-view.json --output "$out/all-sprints.html")
for view in "$tmp"/view-*.json; do
  id=${view##*/view-}
  id=${id%.json}
  (cd "$tmp" && sc-compose render --root "$here" --strict --check-render --file "$here/lite-sprint-report.html.j2" --var-file "$view" --output "$out/sprint-$id.html")
done
