"""phase.json for the atm-bd phase report: collect() -> layout() -> render() (designs D1, D2).

collect() gathers beads, bead history, ATM tasks, discrepancies and warnings into the
phase.json dict; it was copied from the existing phase collector, with globals made
parameters. layout() does all chart computation: positions (percent of the track) for
every bar in both time modes (linear, idle gaps collapsed), lane packing, role groups,
axis ticks in local time for every zoom/device pair, rounds, flags, card text and
discrepancy lists; the Jinja template only loops over the result. render() runs
sc-compose on the layout.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

Row = dict[str, Any]


class CollectError(RuntimeError):
    """A command the collector needs failed; carries the reason and the fix."""

    def __init__(self, reason: str, remedy: str) -> None:
        super().__init__(f"{reason} (remedy: {remedy})")
        self.reason, self.remedy = reason, remedy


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


def load_beads(beads_dir: Path) -> dict[str, Row]:
    return {
        b["id"]: b
        for b in rows(read_json("bd", "list", "--all", "--flat", "--json", "--limit", "0", cwd=beads_dir), "issues")
    }


def history(bead_id: str, beads_dir: Path | None = None) -> list[Row]:
    events = read_json("bd", "history", bead_id, "--events", "--json", cwd=beads_dir)
    state, assignee, result = "open", None, list[Row]()
    for event in sorted(rows(events, "events"), key=lambda x: x.get("created_at", "")):
        event_type = event.get("event_type")
        try:
            update: Row = json.loads(event.get("new_value") or "{}")
        except json.JSONDecodeError:
            update = {}
        before = state, assignee
        state = "closed" if event_type == "closed" else update.get("status", state)
        assignee = update.get("assignee", assignee)
        if (state, assignee) != before:
            result.append({"at": event.get("created_at"), "status": state, "assignee": assignee})
    return result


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
        started = task.get("started_at") or next((e.get("at") for e in ev if e.get("event") == "started"), None)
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


def collect(beads_dir: Path, team: str, phase: str, root: str) -> Row:
    """Return the phase.json dict: phase, team, root, generated_at, sprints, tasks, beads, discrepancies, warnings."""
    by_id = load_beads(beads_dir)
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
    task_beads = {b["id"]: b for b in selected if stage(b) != "other"}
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
    histories = {i: history(i, beads_dir) for i in sorted(scoped)}
    out_beads = {
        i: {
            "title": b.get("title", ""),
            "description": b.get("description", ""),
            "status": b.get("status", ""),
            "type": b.get("issue_type", ""),
            "labels": labels(b),
            "claimed_by": b.get("assignee"),
            "history": histories[i],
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
        "discrepancies": discrepancies(task_list, by_id, sprints, events, task_beads),
        "warnings": warnings(phase),
    }


ROLES = [
    ("phase-lead", "Phase lead"),
    ("architect", "Architect"),
    ("dev", "Dev"),
    ("qa", "QA"),
    ("sanity", "Sanity"),
    ("other", "Rest"),
]
ROLE_KEYS = [r for r, _ in ROLES]
TYPES = ["dev", "fix", "review", "qa", "sanity", "land", "other"]
ROUND_TYPES = ("sanity", "qa")
ZOOMS = [("fit", "Fit", None), ("1d", "1 day", 24), ("6h", "6 h", 6), ("1h", "1 h", 1)]
DEVICES = {"d": (1000, 92), "p": (262, 58)}  # nominal visible track px, min px between tick labels
DATE_GAP = {"d": 130, "p": 110}  # min px between segment date chips
STEPS = [15, 30, 60, 120, 180, 360, 720, 1440, 2880, 4320]  # minutes; sub-day steps divide a day
GAP_MIN = 60  # idle gaps longer than this collapse in compact mode
BREAK_MIN = 24  # width of a collapsed gap, in compact minutes
LANE_H, BAR_H, ROW_PAD = 26, 20, 4


def ts(s) -> Any:
    return None if not s else datetime.fromisoformat(s).timestamp() / 60.0


def slug(s):
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(s))


def dur(m):
    m = round(m)
    d, h, mm = m // 1440, (m % 1440) // 60, m % 60
    if d:
        return f"{d}d {h}h"
    return f"{h}h {mm:02d}m" if h else f"{mm}m"


def hours(m):
    return f"{m / 60:.1f} h"


def pct(v):
    return round(v, 3)


class Scale:
    """Maps epoch minutes to percent of the track. Segments are kept active
    spans; gaps between segments are drawn BREAK_MIN wide (compact mode)."""

    def __init__(self, segs, brk):
        self.segs, self.brk = segs, brk
        self.offs, o = [], 0.0
        for a, b in segs:
            self.offs.append(o)
            o += (b - a) + brk
        self.total = o - brk
        self.pad = max(self.total * 0.012, 3)
        self.span = self.total + 2 * self.pad

    def pos(self, t):
        for (a, b), o in zip(self.segs, self.offs):
            if t <= b:
                return o + max(0.0, t - a) if t >= a else o - self.brk * 0.5
        return self.offs[-1] + (t - self.segs[-1][0])

    def x(self, t):
        return pct((self.pos(t) + self.pad) / self.span * 100)

    def k(self, zoom_h):
        return 1.0 if not zoom_h else round(max(1.0, self.span / (zoom_h * 60)), 3)

    def combos(self):
        """(class suffix, px per minute, device) for every zoom x device pair."""
        return [
            (f"{zk}-{dk}", px * self.k(zh) / self.span, dk) for zk, _, zh in ZOOMS for dk, (px, _) in DEVICES.items()
        ]

    @staticmethod
    def spaced(items, combos, mode, gap_px):
        """Give each item the classes of the combos (suffix, track px, device) where it
        is at least gap_px from the previous shown item (greedy, left to right)."""
        last = {c: None for c, _, _ in combos}
        for it in items:
            cls = []
            for c, track_px, dk in combos:
                if c not in it["ok"]:
                    continue
                if last[c] is None or (it["x"] - last[c]) / 100 * track_px >= gap_px(dk):
                    cls.append(f"{mode}-{c}")
                    last[c] = it["x"]
            it["cls"] = " ".join(cls)
        for it in items:
            it.pop("ok")
        return [it for it in items if it["cls"]]

    def ticks(self, tz, mode):
        """Tick marks for every zoom x device pair; each tick carries the class
        names of the pairs where it is shown."""
        combos = self.combos()
        steps = {c: next((s for s in STEPS if s * ppm >= DEVICES[dk][1]), STEPS[-1]) for c, ppm, dk in combos}
        items = []
        for a, b in self.segs:
            t = (int(a) // 15 + 1) * 15
            while t <= b:
                lt = datetime.fromtimestamp(t * 60, tz)
                mod = lt.hour * 60 + lt.minute
                ok = {
                    c
                    for c, st in steps.items()
                    if (mod % st == 0 if st <= 1440 else mod == 0 and lt.toordinal() % (st // 1440) == 0)
                }
                if ok:
                    day = mod == 0
                    items.append(
                        {
                            "x": self.x(t),
                            "label": lt.strftime("%a %-d") if day else lt.strftime("%H:%M"),
                            "day": day,
                            "ok": ok,
                        }
                    )
                t += 15
        track = [(c, ppm * self.span, dk) for c, ppm, dk in combos]  # px of the whole track per combo
        return self.spaced(items, track, mode, lambda dk: DEVICES[dk][1] * 0.9)

    def seg_marks(self, tz, mode):
        """Date chip at each segment start and a break marker for each collapsed gap."""
        combos = [(c, ppm * self.span, dk) for c, ppm, dk in self.combos()]
        dates = self.spaced(
            [
                {
                    "x": self.x(a),
                    "label": datetime.fromtimestamp(a * 60, tz).strftime("%a %b %-d %H:%M"),
                    "ok": {c for c, _, _ in combos},
                }
                for a, _ in self.segs
            ],
            combos,
            mode,
            lambda dk: DATE_GAP[dk],
        )
        breaks = []
        for (a0, b0), (a1, _) in zip(self.segs, self.segs[1:]):
            x0, x1 = self.x(b0), self.x(a1)
            breaks.append({"x": x0, "w": pct(x1 - x0), "label": f"{dur(a1 - b0)} idle"})
        return dates, breaks


def merge(iv, gap):
    out = []
    for a, b in sorted(iv):
        if out and a - out[-1][1] <= gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [tuple(x) for x in out]


def layout(phase: dict, tz: str = "America/Los_Angeles", command: str = "") -> dict:
    """Compute every position, label and count of the report from phase.json data."""
    zone = ZoneInfo(tz)
    P = {**phase, "tasks": [dict(t) for t in phase["tasks"]]}  # layout() never mutates its input
    gen = ts(P["generated_at"])
    gen_dt = datetime.fromtimestamp(gen * 60, zone)
    fmt = lambda m: "—" if m is None else datetime.fromtimestamp(m * 60, zone).strftime("%a %b %-d %H:%M")
    beads, roster = P.get("beads", {}), P.get("roster", {})
    tasks = P["tasks"]
    sprint_ids = [s["id"] for s in P["sprints"]]

    def role_of(agent, fallback=None):
        r = roster.get(agent) or fallback or "other"
        return r if r in ROLE_KEYS else "other"

    def type_of(t):
        return t["type"] if t["type"] in TYPES else "other"

    for t in tasks:
        t["_a"], t["_s"] = ts(t["assigned_at"]), ts(t["started_at"])
        t["_e"] = ts(t["closed_at"]) if t["closed_at"] else gen
        t["_open"] = not t["closed_at"]
        t["_id"] = "t-" + slug(t["task_id"])

    # ---- discrepancies: collector rows plus derived bead-not-closed rows ----
    sprint_of_bead = {t["bead_id"]: t["sprint_id"] for t in tasks}
    for s in P["sprints"]:
        for c in s.get("children", []):
            sprint_of_bead.setdefault(c, s["id"])
    last_task_of_bead = {}
    for t in sorted(tasks, key=lambda t: t["_a"]):
        last_task_of_bead[t["bead_id"]] = t
    task_by_id = {t["task_id"]: t for t in tasks}
    discs = []
    for d in P.get("discrepancies", []):
        t = task_by_id.get(d.get("task_id")) or last_task_of_bead.get(d.get("bead_id"))
        discs.append(
            {
                **d,
                "derived": False,
                "sprint": t["sprint_id"] if t else sprint_of_bead.get(d.get("bead_id"), ""),
                "bar": t["_id"] if t else "",
            }
        )
    reported = {d.get("bead_id") for d in discs}
    not_closed = []
    for b, t in last_task_of_bead.items():
        bd = beads.get(b)
        status = bd["status"] if bd else "missing"
        if status != "closed":
            not_closed.append(
                {
                    "bead": b,
                    "title": (bd or {}).get("title", "(bead not in bead set)"),
                    "status": status,
                    "claimed_by": (bd or {}).get("claimed_by") or "—",
                    "sprint": t["sprint_id"],
                    "task": t["task_id"],
                    "outcome": t["outcome"] or "open",
                    "bar": t["_id"],
                }
            )
            if b not in reported:
                discs.append(
                    {
                        "kind": "bead-not-closed",
                        "bead_id": b,
                        "task_id": t["task_id"],
                        "detail": f"bead status {status}",
                        "derived": True,
                        "sprint": t["sprint_id"],
                        "bar": t["_id"],
                    }
                )
    for d in discs:
        det = d.get("detail") or ""
        if re.match(r"^\d{4}-\d\d-\d\dT", det):
            det = fmt(ts(det))
        d["detail_text"] = det
        d["key"] = slug(d["sprint"])
    disc_by_task = {}
    for d in discs:
        disc_by_task.setdefault(d.get("task_id"), []).append(f"{d['kind']}: {d['detail_text']}")

    def flags(t):
        bd = beads.get(t["bead_id"])
        f = []
        if not bd:
            f.append("bead missing from bead set")
        elif bd["status"] != "closed":
            f.append(f"bead not closed (status {bd['status']})")
        if not t["started_at"]:
            f.append("task never started")
        for x in disc_by_task.get(t["task_id"], []):
            if x not in f and not x.startswith("task-closed-bead-open"):
                f.append(x)
        return f

    # ---- per-sprint blocks ----
    blocks, srows = [], []
    all_agents = list(dict.fromkeys(list(roster) + [t["agent"] for t in tasks]))
    task_role = {t["agent"]: t.get("role") for t in tasks}
    for si, s in enumerate(P["sprints"]):
        st = sorted([t for t in tasks if t["sprint_id"] == s["id"]], key=lambda t: (t["_a"], t["task_id"]))
        key = slug(s["id"])
        is_open = not s.get("closed_at")
        t0 = min([t["_a"] for t in st] or [ts(s.get("created_at")) or gen])
        t1 = max([t["_e"] for t in st] + [ts(s["closed_at"]) if s.get("closed_at") else gen])
        # rounds: a round opens at a sanity/qa task that follows dev/fix/review work
        rnd, prev = 0, None
        for t in st:
            ty = type_of(t)
            if ty in ROUND_TYPES and prev not in ROUND_TYPES:
                rnd += 1
            t["_r"] = rnd
            if t["outcome"] in ("completed", None):
                prev = ty
        nrounds = rnd
        live = [t for t in st if t["outcome"] in ("completed", None)]
        for i, t in enumerate(live):
            t["_prev"] = live[i - 1] if i else None
            t["_next"] = live[i + 1] if i + 1 < len(live) else None
        active_iv = merge([(t["_a"], t["_e"]) for t in st] + [(t1, t1)], GAP_MIN)
        active = sum(b - a for a, b in merge([(t["_a"], t["_e"]) for t in st], 0)) if st else 0
        scales = {"l": Scale([(t0, t1)], 0), "c": Scale(active_iv, BREAK_MIN)}
        sdiscs = [d for d in discs if d["sprint"] == s["id"]]

        bars_by_agent = {}
        for t in st:
            ty, f = type_of(t), flags(t)
            bd = beads.get(t["bead_id"], {})
            label = t["bead_id"].split(".")[-1].replace("sanity", "san")  # bead suffix: the id people know
            if t["outcome"] in ("cancelled", "refused"):
                label += " ✕"
            stage = {"sanity": "sanity", "qa": "qa", "fix": "fix"}
            chain = (
                " → ".join(
                    f"{x['bead_id']}"
                    for x in st
                    if x["_r"] == t["_r"] and type_of(x) in stage and x["outcome"] in ("completed", None)
                )
                if t["_r"]
                else ""
            )
            meta = [
                ("Task", t["task_id"]),
                ("Type", ty + (f" · bead {bd['type']}" if bd.get("type") else "")),
                ("Agent", f"{t['agent']} ({role_of(t['agent'], t.get('role'))})"),
                ("Outcome", t["outcome"] or "none yet (task open)"),
                ("Assigned", fmt(t["_a"]) + (f" by {t['assigner']}" if t.get("assigner") else "")),
                ("Started", fmt(t["_s"]) if t["_s"] else "never started"),
                ("Closed", fmt(ts(t["closed_at"])) if t["closed_at"] else "not closed"),
                ("Duration", dur(t["_e"] - t["_a"]) + (" (to generated_at)" if t["_open"] else "")),
                ("Round", f"{t['_r']} of {nrounds}" if t["_r"] else "before QA rounds"),
            ]
            if chain:
                meta.append(("Chain", chain))
            if t.get("_prev") is not None or t.get("_next") is not None:
                meta.append(
                    (
                        "Prev → next",
                        (
                            f"{t['_prev']['bead_id'] if t.get('_prev') else '—'} → "
                            f"{t['_next']['bead_id'] if t.get('_next') else '—'}"
                        ),
                    )
                )
            span = max(t["_e"] - t["_a"], 1e-9)
            bars_by_agent.setdefault(t["agent"], []).append(
                {
                    "id": t["_id"],
                    "task": t["task_id"],
                    "bead": t["bead_id"],
                    "type": ty,
                    "outcome": "open" if t["_open"] else (t["outcome"] or "none"),
                    "flag": bool(f),
                    "round": t["_r"],
                    "xl": scales["l"].x(t["_a"]),
                    "wl": pct(scales["l"].x(t["_e"]) - scales["l"].x(t["_a"])),
                    "xc": scales["c"].x(t["_a"]),
                    "wc": pct(scales["c"].x(t["_e"]) - scales["c"].x(t["_a"])),
                    "wait": pct(((t["_s"] if t["_s"] is not None else t["_e"]) - t["_a"]) / span * 100),
                    "started": t["_s"] is not None,
                    "label": label,
                    "card": {
                        "id": t["bead_id"],
                        "status": bd.get("status", "missing"),
                        "title": bd.get("title", "(bead not found)"),
                        "desc": bd.get("description", ""),
                        "labels": " · ".join(bd.get("labels", [])),
                        "meta": "\n".join(f"{k}\t{v}" for k, v in meta),
                        "flags": "\n".join(f),
                    },
                    "_a": t["_a"],
                    "_e": t["_e"],
                }
            )
        groups, idle = [], []
        for rk, rname in ROLES:
            agents = [a for a in all_agents if role_of(a, task_role.get(a)) == rk]
            rows = []
            for a in agents:
                bars = bars_by_agent.get(a, [])
                if not bars:
                    idle.append(a)
                    continue
                lanes = []
                for b in bars:  # first-fit lane packing on time overlap
                    li = next((i for i, end in enumerate(lanes) if end <= b["_a"]), None)
                    if li is None:
                        lanes.append(b["_e"])
                        li = len(lanes) - 1
                    else:
                        lanes[li] = b["_e"]
                    b["top"] = ROW_PAD + li * LANE_H
                rows.append(
                    {
                        "name": a,
                        "n": len(bars),
                        "lanes": len(lanes),
                        "height": ROW_PAD * 2 + len(lanes) * LANE_H - (LANE_H - BAR_H),
                        "bars": bars,
                        "role_note": roster.get(a) if rk == "other" and roster.get(a) not in (None, "other") else "",
                    }
                )
            if rows:
                groups.append(
                    {
                        "role": rk,
                        "label": rname,
                        "n_agents": len(rows),
                        "n_tasks": sum(r["n"] for r in rows),
                        "agents": rows,
                    }
                )
        for g in groups:
            for r in g["agents"]:
                for b in r["bars"]:
                    del b["_a"], b["_e"]
        modes = {}
        for mk, sc in scales.items():
            dates, breaks = sc.seg_marks(zone, mk)
            modes[mk] = {
                "ticks": sc.ticks(zone, mk),
                "dates": dates,
                "breaks": breaks,
                "now": sc.x(gen) if t0 <= gen <= t1 + 1 else None,
                "k": {z: sc.k(zh) for z, _, zh in ZOOMS},
            }
        rbands = []
        for r in range(1, nrounds + 1):
            rt = [t for t in st if t["_r"] == r and type_of(t) in ("sanity", "qa", "fix")]
            if rt:
                a, b = min(t["_a"] for t in rt), max(t["_e"] for t in rt)
                band = {"r": r, "alt": r % 2 == 0}
                for mk, sc in scales.items():
                    band["x" + mk], band["w" + mk] = sc.x(a), pct(sc.x(b) - sc.x(a))
                rbands.append(band)
        nflag = sum(b["flag"] for g in groups for r in g["agents"] for b in r["bars"])
        title = s.get("title") or s["id"]
        short = re.sub(r"^Sprint\s+\S+:\s*", "", title)
        counts = {ty: sum(1 for t in st if type_of(t) == ty) for ty in TYPES}
        blocks.append(
            {
                "key": key,
                "id": s["id"],
                "index": si + 1,
                "title": title,
                "short": short,
                "desc": s.get("description") or beads.get(s["id"], {}).get("description", ""),
                "status": s.get("status", "open"),
                "open": is_open,
                "flag": bool(sdiscs) or nflag > 0,
                "start_text": fmt(t0),
                "end_text": "open (drawn to generated_at)" if is_open else fmt(t1),
                "elapsed": dur(t1 - t0),
                "active": hours(active),
                "n_tasks": len(st),
                "n_rounds": nrounds,
                "rounds_text": f"{nrounds} round{'' if nrounds == 1 else 's'}",
                "n_disc": len(sdiscs),
                "n_flag": nflag,
                "counts": counts,
                "prev": slug(sprint_ids[si - 1]) if si else "",
                "next": slug(sprint_ids[si + 1]) if si + 1 < len(sprint_ids) else "",
                "prev_id": sprint_ids[si - 1] if si else "",
                "next_id": sprint_ids[si + 1] if si + 1 < len(sprint_ids) else "",
                "groups": groups,
                "idle": idle,
                "rounds": rbands,
                "discs": sdiscs,
                "modes": modes,
                "_t0": t0,
                "_t1": t1,
                "_st": st,
                "_sc": scales,
            }
        )

    # ---- summary: one row per sprint on one linear phase axis ----
    p0 = min(b["_t0"] for b in blocks)
    p1 = max([b["_t1"] for b in blocks] + [gen])
    psc = Scale([(p0, p1)], 0)
    sticks = []
    for tk in psc.ticks(zone, "s"):
        cls = [c for c in tk["cls"].split() if c.startswith("s-fit-")]
        if cls:
            sticks.append({**tk, "cls": " ".join(cls)})
    ranks = {}
    for name, keyf in [
        ("rounds", lambda b: -b["n_rounds"]),
        ("elapsed", lambda b: -(b["_t1"] - b["_t0"])),
        ("disc", lambda b: -(b["n_disc"] + b["n_flag"])),
        ("tasks", lambda b: -b["n_tasks"]),
    ]:
        for i, b in enumerate(sorted(blocks, key=lambda b: (keyf(b), b["index"]))):
            ranks.setdefault(b["key"], {})[name] = i + 1
    for b in blocks:
        t0, t1, st, scs = b.pop("_t0"), b.pop("_t1"), b.pop("_st"), b.pop("_sc")
        L = max(t1 - t0, 1e-9)
        segs = [
            {"x": pct((t["_a"] - t0) / L * 100), "w": pct((t["_e"] - t["_a"]) / L * 100), "type": type_of(t)}
            for t in st
            if t["outcome"] in ("completed", None)
        ]
        b["mini"] = [
            {
                "type": type_of(t),
                **{
                    k + mk: v
                    for mk, sc in scs.items()
                    for k, v in (("x", sc.x(t["_a"])), ("w", pct(sc.x(t["_e"]) - sc.x(t["_a"]))))
                },
            }
            for t in st
            if t["outcome"] in ("completed", None)
        ]
        srows.append(
            {
                "key": b["key"],
                "id": b["id"],
                "short": b["short"],
                "status": b["status"],
                "open": b["open"],
                "flag": b["flag"],
                "x": psc.x(t0),
                "w": pct(psc.x(t1) - psc.x(t0)),
                "segs": segs,
                "elapsed": b["elapsed"],
                "active": b["active"],
                "n_tasks": b["n_tasks"],
                "n_rounds": b["n_rounds"],
                "rounds_text": b["rounds_text"],
                "n_disc": b["n_disc"],
                "n_flag": b["n_flag"],
                "rank": {"order": b["index"], **ranks[b["key"]]},
                "card": {
                    "id": b["id"],
                    "status": b["status"],
                    "title": b["title"],
                    "desc": b["desc"],
                    "labels": "",
                    "meta": "\n".join(
                        f"{k}\t{v}"
                        for k, v in [
                            ("First assign", b["start_text"]),
                            ("Closed", b["end_text"]),
                            ("Elapsed", b["elapsed"]),
                            ("Active", b["active"]),
                            ("Rounds", str(b["n_rounds"])),
                            ("Tasks", str(b["n_tasks"])),
                            ("Mix", " · ".join(f"{k} {v}" for k, v in b["counts"].items() if v)),
                            ("Discrepancies", str(b["n_disc"])),
                        ]
                    ),
                    "flags": "" if not b["n_disc"] else f"{b['n_disc']} discrepancies",
                },
            }
        )
    warnings = [
        {"x": psc.x(ts(w["at"])), "when": fmt(ts(w["at"])), "code": w.get("code", ""), "text": w.get("text", "")}
        for w in P.get("warnings", [])
    ]
    counts = {ty: sum(1 for t in tasks if type_of(t) == ty) for ty in TYPES}
    off = (gen_dt.utcoffset() or timedelta(0)).total_seconds() / 60
    layout = {
        "meta": {
            "phase": P["phase"],
            "team": P["team"],
            "root": P["root"],
            "generated_at": P["generated_at"],
            "generated_text": fmt(gen),
            "tz": tz,
            "command": command,
            "tz_abbr": gen_dt.strftime("%Z"),
            "utc_offset": f"UTC{'+' if off >= 0 else '−'}{int(abs(off)) // 60:02d}:{int(abs(off)) % 60:02d}",
            "elapsed": dur(p1 - p0),
            "gap_min": GAP_MIN,
        },
        "kpis": [
            {"n": len(blocks), "label": "sprints", "tone": ""},
            {"n": sum(b["open"] for b in blocks), "label": "sprints open", "tone": ""},
            {"n": len(tasks), "label": "tasks", "tone": ""},
            {"n": sum(b["n_rounds"] for b in blocks), "label": "QA rounds", "tone": ""},
            {"n": dur(p1 - p0), "label": "elapsed", "tone": ""},
            {"n": len(not_closed), "label": "task beads not closed", "tone": "bad" if not_closed else ""},
            {"n": len(discs), "label": "discrepancies", "tone": "bad" if discs else ""},
            {"n": len(warnings), "label": "warnings", "tone": "warn" if warnings else ""},
        ],
        "types": [{"key": ty, "n": counts[ty]} for ty in TYPES if counts[ty]],
        "zooms": [{"key": z, "label": l} for z, l, _ in ZOOMS],
        "tick_classes": [
            {"cls": f"{m}-{z}-{d}", "body": "cmp" if m == "c" else "lin", "zoom": z, "dev": d}
            for m in ("l", "c")
            for z, _, _ in ZOOMS
            for d in DEVICES
        ],
        "roles": ROLE_KEYS,
        "summary": {"ticks": sticks, "now": psc.x(gen), "warnings": warnings, "rows": srows},
        "sprints": blocks,
        "discrepancies": discs,
        "not_closed": not_closed,
        "warnings": warnings,
    }
    return layout


TEMPLATE = Path(__file__).parent / "report_templates" / "phase-report.html.j2"


class ReportRenderError(Exception):
    """A refused render: the reason plus the exact remedy."""

    def __init__(self, reason: str, remedy: str) -> None:
        self.reason, self.remedy = reason, remedy
        super().__init__(f"{reason} {remedy}")


def render(phase_json: Path, out_html: Path, tz: str = "America/Los_Angeles") -> None:
    """The one shared render entry: phase.json -> layout() -> sc-compose render --strict --check-render."""
    if shutil.which("sc-compose") is None:
        raise ReportRenderError(
            "SC-COMPOSE MISSING sc-compose was not found on PATH;", "install sc-compose 1.9.0, then rerun."
        )
    data = layout(
        json.loads(phase_json.read_text(encoding="utf-8")),
        tz,
        f"python -m atm_bd.phase_report {phase_json.name} {out_html.name} --tz {tz}",
    )
    with tempfile.TemporaryDirectory(prefix="atm-bd-report-") as tmp:  # sc-compose writes its logs to its cwd
        (Path(tmp) / "layout.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        done = subprocess.run(
            [
                "sc-compose",
                "render",
                "--strict",
                "--check-render",
                "--root",
                str(TEMPLATE.parent),
                "--file",
                str(TEMPLATE),
                "--var-file",
                "layout.json",
                "--output",
                str(out_html.resolve()),
            ],
            cwd=tmp,
            capture_output=True,
            text=True,
            check=False,
            stdin=subprocess.DEVNULL,
        )
    if done.returncode:
        raise ReportRenderError(
            f"REPORT RENDER FAILED sc-compose exited {done.returncode}: {done.stderr.strip()[:2000]}",
            f"fix {TEMPLATE.name} or layout() for {phase_json}, then rerun.",
        )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("phase_json", type=Path)
    ap.add_argument("out_html", type=Path)
    ap.add_argument("--tz", default="America/Los_Angeles")
    args = ap.parse_args(argv)
    try:
        render(args.phase_json, args.out_html, args.tz)
    except ReportRenderError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
