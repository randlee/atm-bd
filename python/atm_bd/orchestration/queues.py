"""Read-only phase queue report. The collectors (bd, atm, host, git, github) run in parallel and each fails alone;
queues classifies their rows. Readiness is the bd collector's answer only (bd ready, or ready_ids when bd ready
failed): queues computes none itself (phase-m requirements 1-3)."""
from __future__ import annotations

import json
import sys
import time
import tomllib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from atm_bd.collectors import Failure, Result, atm, bd, git, github, host

from . import atm_bd, command, config
from .log import error_message
from .result import Err

SCHEMA = "atm-bd-orchestration/bead-queues/v1"
# #609, Rand: "the 'atm-bd queues' is required to always return an actionable result. if bd timeout occurs, the
# known results must be shown and a reasonable message displayed." So: 0 complete, 3 partial, 2 nothing usable.
COMPLETE, FAILED, PARTIAL = 0, 2, 3
QA, FINDING, PLAN_REVIEW = "stage:qa", "stage:finding", "stage:plan-review"
QUEUES = [
    ("in_flight", "In flight (ATM task open)", "assignee"),
    ("task_bead_closed", "ATM task open, bead closed", "assignee (close task)"),
    ("task_stalled", "Active task, assignee stopped (reminders unanswered)", "lead -> re-engage assignee"),
    ("claimed_no_task", "Claimed (in_progress), no ATM task", "lead (verify)"),
    ("needs_plan_review", "Plan review ready -> needs dispatch", "lead -> quality-mgr"),
    ("needs_dev", "Dev ready -> needs dispatch", "lead -> dev"),
    ("needs_qa", "Dev complete -> needs QA dispatch", "lead -> quality-mgr"),
    ("needs_fix", "QA FAIL -> fix ready, needs dispatch", "lead -> dev"),
    ("needs_finding_fix", "Finding -> needs fix dispatch", "lead -> dev"),
    ("minor_backlog", "Minor finding (backlog)", "lead (schedule)"),
    ("container_closable", "All children closed -> close it", "lead"),
    ("ready_other", "Other ready, no task", "lead"),
    ("stack_incoherent", "Stack needs the stack writer", "lead (stack writer)"),
    ("not_ready", "Not ready (prerequisite open)", "-"),
]
QUIET = {"in_flight", "not_ready"}
# With no bead rows (bd failed, no cache file) these still count, from ATM tasks whose id starts with "<root>.".
ATM_ONLY = {"in_flight", "task_stalled"}
NEEDS_ATM = ATM_ONLY | {"task_bead_closed", "claimed_no_task"}
STALL_REMINDERS = 3
NOT_READY_KINDS = {
    "sprint": "sprint", "group": "sprint", "dev": "dev", "fix": "fix", "finding": "fix",
    "qa": "qa", "plan-review": "review", "review": "review",
}


ROOT_ERRORS = {  # Rand 2026-12-20: missing and unlabeled exit 2; undetermined shows what is known and exits 3
    "missing": "phase {phase} has no root bead {root}: pour it, or restore it if it was removed",
    "unlabeled": "root {root} lacks label phase-{phase}: run `bd update {root} --add-label phase-{phase}`",
    "undetermined": "root {root} state unknown (bd did not answer in time): if it was never poured, pour it; "
    "if it lacks the label, run `bd update {root} --add-label phase-{phase}`",
}


class QueueFailure(Exception):
    """The phase file cannot be read; nothing else is shown."""


def _timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def age(value: str | None, now: datetime) -> str:
    stamp = _timestamp(value)
    if stamp is None:
        return "-"
    minutes = int((now - stamp).total_seconds() // 60)
    return f"{minutes}m" if minutes < 60 else f"{minutes // 60}h{minutes % 60:02d}" if minutes < 2880 else f"{minutes // 1440}d"


def _stage(bead: dict[str, Any]) -> str:
    return next((label for label in bead.get("labels") or [] if isinstance(label, str) and label.startswith("stage:")), "-")


def _meta(bead: dict[str, Any] | None) -> dict[str, Any]:
    metadata = (bead or {}).get("metadata")
    return metadata if isinstance(metadata, dict) else {}


def _not_ready_kind(bead: dict[str, Any]) -> str:
    metadata = _meta(bead)
    for value in (_stage(bead).removeprefix("stage:"), metadata.get("template_kind"), metadata.get("kind"), metadata.get("role")):
        if isinstance(value, str) and value in NOT_READY_KINDS:
            return NOT_READY_KINDS[value]
    return "other"


def _resolve(args, repo_root: Path) -> tuple[str, str | None, str, Path]:
    """root, integration branch, base branch and code checkout."""
    if args.phase:
        result = atm_bd.phase_file(str(repo_root), args.phase)
        if isinstance(result, Err):
            raise QueueFailure(f"atm-bd queues --phase {args.phase}: {error_message(asdict(result.error))}")
        phase_path = repo_root / ".atm-bd" / f"phase-{args.phase}.toml"
        try:
            raw = tomllib.loads(phase_path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as error:
            raise QueueFailure(f"{phase_path}: {error}: repair the phase file") from error
        base = raw.get("base_branch") or "origin/develop"
        # Phase-m requirement 12: queues works for repositories not hosted on GitHub, so no GitHub origin is required.
        checkout = result.value.code_checkout
        return result.value.root_id, raw.get("integration_branch"), base, repo_root / checkout if checkout else repo_root
    root = args.root
    phase = root.rsplit("-phase-", 1)[-1]
    if not phase or phase == root:
        raise QueueFailure(f"atm-bd queues --root {root}: root must be <prefix>-phase-<phase>: provide a phase root id")
    # The root row supplies the integration branch when --root bypasses the phase file.
    return root, None, "origin/develop", repo_root


def _start(rows: list[dict[str, Any]] | None, root: str) -> str | None:
    """The phase's start commit (Rand): the root's metadata.base, else metadata.base_commit on a <root>.end-* row."""
    if rows is None:
        return None  # no rows, no cache: unknown, so git skips the landing check
    base = next((_meta(row).get("base") for row in rows if row["id"] == root), None)
    ends = (_meta(row).get("base_commit") for row in rows if row["id"].startswith(f"{root}.end-"))
    return base or next((value for value in ends if value), "")  # "": git's ancestry fallback


def _root_state(root: str, beads: dict[str, Any]) -> dict[str, Any]:
    """open or closed (title, closed_at, close_reason) from the root row; else the bd collector's root check."""
    row = next((row for row in beads["rows"] or [] if row["id"] == root), None) or beads.get("root_row")
    if row is None or beads["root"] in ("missing", "unlabeled"):
        return {"state": beads["root"]}  # present (bd show found it; rows unread), missing, unlabeled, undetermined
    keys = ("title", "closed_at", "close_reason")
    return {"state": "closed" if row.get("status") == "closed" else "open"} | {key: row.get(key) for key in keys}


def classify(rows, ready, tasks, root: str, now: datetime) -> dict[str, list[dict[str, Any]] | None]:
    """Each bead into its queue (REQ-ABD-0090, queues and labels unchanged); a queue its sources cannot fill is None.
    `ready` is the bd collector's set: readiness is never computed here (phase-m requirement 3)."""
    queues: dict[str, Any] = {key: [] for key, _, _ in QUEUES}
    by_id = {row["id"]: row for row in rows or []}
    scope = set(by_id) - {root}

    def deps(bead: dict[str, Any], kind: str) -> list[str]:
        return [dep["depends_on_id"] for dep in bead.get("dependencies") or []
                if isinstance(dep, dict) and dep.get("issue_id", bead["id"]) == bead["id"]
                and dep.get("type") == kind and isinstance(dep.get("depends_on_id"), str)]

    def add(key: str, bead: dict[str, Any], when: str | None, detail: str = "") -> None:
        row = {"queue": key, "id": bead["id"], "stage": _stage(bead).removeprefix("stage:"),
               "status": bead.get("status", "unknown"), "assignee": bead.get("assignee") or "-",
               "priority": bead.get("priority"), "since": when, "age": age(when, now),
               "title": bead.get("title", ""), "detail": detail}
        if key == "not_ready":
            row["kind"] = _not_ready_kind(bead)
        queues[key].append(row)

    task_by_id = {task["task_id"]: task for task in tasks or []}
    for task_id, task in task_by_id.items():
        if rows is None:  # bead rows unread: ATM tasks of this phase alone
            bead = {"id": task_id} if task_id.startswith(f"{root}.") else None
        else:
            bead = by_id.get(task_id) if task_id in scope else None
        if bead is None or _stage(bead) == "stage:stack":
            continue
        key = "task_bead_closed" if bead.get("status") == "closed" else "in_flight"
        if key == "in_flight" and task.get("state") == "active" and (task.get("reminder_count") or 0) >= STALL_REMINDERS:
            key = "task_stalled"
        when = bead.get("closed_at") if key == "task_bead_closed" else task.get("assigned_at")
        add(key, bead, when, f"task {task.get('state')}, assignee {task.get('assignee')}, {task.get('reminder_count', 0)} reminders")

    children: dict[str, list[dict[str, Any]]] = {}
    for bead in rows or []:
        parent = bead.get("parent")
        if isinstance(parent, str) and parent and bead.get("status") != "closed":
            children.setdefault(parent, []).append(bead)
    for bead_id in sorted(scope):
        bead = by_id[bead_id]
        stage, metadata = _stage(bead), _meta(bead)
        if stage == "stage:stack" or bead_id in task_by_id or bead.get("status") == "closed":
            continue
        open_children = children.get(bead_id, [])
        since = bead.get("updated_at") or bead.get("created_at")
        if stage == "stage:sprint" and not open_children:
            add("container_closable", bead, since, "no open children")
            continue
        if bead.get("status") == "in_progress":
            add("claimed_no_task", bead, bead.get("started_at") or bead.get("updated_at"))
            continue
        if bead.get("status") != "open" or bead_id not in ready:
            blockers = [dep for dep in deps(bead, "blocks") if dep in by_id]
            add("not_ready", bead, since, "blocked by " + ",".join(blockers) if blockers else f"status {bead.get('status')}")
            continue
        if open_children:
            add("not_ready", bead, since, "open children " + ",".join(child["id"] for child in open_children[:3]))
        elif stage == PLAN_REVIEW:
            add("needs_plan_review", bead, since)
        elif stage == "stage:dev":
            add("needs_dev", bead, since, f"difficulty {metadata.get('difficulty', '-')}")
        elif stage == "stage:fix":
            add("needs_fix", bead, since, f"{metadata.get('finding_ref', '-')} round {metadata.get('round', '-')} filed by {metadata.get('filed_by', '-')}")
        elif stage == QA:
            add("needs_qa", bead, since)
        elif stage == FINDING:
            key = "minor_backlog" if str(metadata.get("severity", "")).lower() == "minor" else "needs_finding_fix"
            add(key, bead, since, f"{metadata.get('severity', '-')} by {metadata.get('reviewer', '-')}")
        else:
            add("ready_other", bead, since)
    for key in queues:
        if (rows is None and key not in ATM_ONLY | {"stack_incoherent"}) or (tasks is None and key in NEEDS_ATM):
            queues[key] = None  # rendered as `?`, never as an empty queue
        else:
            queues[key].sort(key=lambda row: (row["priority"] if row["priority"] is not None else 9, row["id"]))
    return queues


def build(args, repo_root: Path, *, now: datetime | None = None, runner=command.run, clock=time.monotonic,
          collect_host=host.collect, collect_git=git.collect, collect_github=github.collect) -> dict[str, Any]:
    """Run the collectors in parallel. git never waits on bd: only a landed trunk's start commit comes from bd's
    rows, resolved lazily (Rand 2026-12-20). A failed collector is listed in `unavailable`; the others still show."""
    now = now or datetime.now(UTC)
    deadline = clock() + args.timeout  # --timeout bounds every bd call from here (phase-m requirement 8)
    root, integration_branch, base_branch, code_root = _resolve(args, repo_root)
    phase = root.rsplit("-phase-", 1)[-1]
    # The phase decides the ATM team and identity, as in the console; the caller's ATM_TEAM and ATM_IDENTITY never do.
    caller = config.phase_caller(repo_root, phase)
    if isinstance(caller, Err):
        raise QueueFailure(f"atm-bd queues: {error_message(asdict(caller.error))}")

    def stack(beads) -> tuple[Result, Result | None]:
        trunk = integration_branch or _meta(next((r for r in beads.result().data["rows"] or [] if r["id"] == root),
                                                 None)).get("integration_branch")
        if not trunk:
            fix = "add integration_branch to the phase file"
            return Result("git", failure=Failure("git", "no integration_branch: stack not checked", fix)), None
        trunk = trunk if trunk.startswith("origin/") else f"origin/{trunk}"
        found = collect_git(trunk, base_branch, code_root, runner, start=lambda: _start(beads.result().data["rows"], root))
        if not (args.stack and found.data):  # --stack: also read the layers' PRs from GitHub (GitHub mode only)
            return found, None
        return found, collect_github(trunk, [layer["branch"] for layer in found.data["layers"]], code_root, runner)

    with ThreadPoolExecutor(4) as pool:
        beads = pool.submit(bd.collect, phase, root, repo_root, args.timeout, runner, now, deadline, clock)
        tasks = pool.submit(atm.collect, phase, caller.value.team, caller.value.lead, repo_root, runner)
        hosted = pool.submit(collect_host, list(dict.fromkeys([repo_root, code_root])))
        stacked = pool.submit(stack, beads)
    beads, tasks, hosted, (stacked, hub) = beads.result(), tasks.result(), hosted.result(), stacked.result()
    failures = beads.data["failures"] + [r.failure for r in (tasks, hosted, stacked, hub) if r and r.failure]
    rows = beads.data["rows"]
    queues = classify(rows, beads.data["ready"] or set(), tasks.data["tasks"] if tasks.data else None, root, now)
    hub_data = hub.data if hub and hub.data and hub.data["mode"] == "github" else None
    issues = (stacked.data or {}).get("issues", []) + (hub_data or {}).get("issues", [])
    if issues:
        trunk = stacked.data["trunk"] if stacked.data else ""
        queues["stack_incoherent"] = [{"queue": "stack_incoherent", "id": f"stack:{trunk}", "stage": "stack",
                                       "status": "open", "assignee": "-", "priority": None, "since": None, "age": "-",
                                       "title": f"stack on {trunk}", "detail": "; ".join(issues)}]
    state = _root_state(root, beads.data)
    if state["state"] in ROOT_ERRORS:
        fix = ROOT_ERRORS[state["state"]].format(phase=phase, root=root)
        failures.append(Failure("bd", f"root {root}: {state['state']}", fix.split(": ", 1)[1]))
    return {"schema": SCHEMA, "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "phase": phase, "root": root,
            "root_state": state, "integration_branch": integration_branch, "read_at": beads.data["read_at"],
            "stale": beads.data["stale"], "ready_source": beads.data["ready_source"] if rows is not None else None,
            "host": hosted.data, "stack": stacked.data, "github": hub_data, "queues": queues,
            "unavailable": [asdict(failure) for failure in failures]}


def exit_code(report: dict[str, Any]) -> int:
    if report["root_state"]["state"] in ("missing", "unlabeled"):
        return FAILED
    if report["queues"]["needs_dev"] is None and report["queues"]["in_flight"] is None:
        return FAILED  # neither bead rows nor ATM tasks: nothing usable
    return PARTIAL if report["unavailable"] else COMPLETE


def cron(report: dict[str, Any], state_file: Path, min_age: int, *, now: datetime | None = None) -> dict[str, Any] | None:
    try:
        seen = set(json.loads(state_file.read_text(encoding="utf-8")).get("reported", []))
    except FileNotFoundError:
        seen = set()
    except (OSError, ValueError, AttributeError) as error:
        raise QueueFailure(f"{state_file}: {error}: repair or remove the queue state file") from error
    now = now or datetime.now(UTC)
    present, new_rows = set(), []
    for key, rows in report["queues"].items():
        if key in QUIET:
            continue
        if rows is None:  # unread this run: keep what was reported, so it neither re-fires nor reads as "no rows"
            present |= {identity for identity in seen if identity.startswith(f"{key}:")}
            continue
        for row in rows:
            identity = f"{key}:{row['id']}"
            entered = _timestamp(row["since"])
            if min_age > 0 and entered is not None and now - entered < timedelta(minutes=min_age):
                continue
            present.add(identity)
            if identity not in seen:
                new_rows.append(row)
    state_file.parent.mkdir(parents=True, exist_ok=True)
    if state_file.parent.name == "bead-queues" and not (state_file.parent / ".gitignore").exists():
        (state_file.parent / ".gitignore").write_text("*\n", encoding="utf-8")
    state_file.write_text(json.dumps({"schema": SCHEMA, "reported": sorted(present)}, indent=1) + "\n", encoding="utf-8")
    if not new_rows and not report["unavailable"]:
        return None
    labels = {key: (label, actor) for key, label, actor in QUEUES}
    for row in new_rows:
        row["label"], row["next_actor"] = labels[row["queue"]]
    keys = ("schema", "generated_at", "root", "integration_branch", "unavailable")
    return {key: report[key] for key in keys} | {"rows": new_rows}


def _short(text: str, size: int) -> str:
    return text if len(text) <= size else text[:size - 1] + "…"


def render(report: dict[str, Any], show_all: bool) -> str:
    queues, phase, root, state = report["queues"], report["phase"], report["root"], report["root_state"]
    lines = [f"Bead queues · descendants of {root} · {report['generated_at']}"]
    alerts = [f"  ! {f['source']}: {f['error']}: {f['fix']}" for f in report["unavailable"]
              if not f["error"].startswith(f"root {root}: ")]
    why = ROOT_ERRORS.get(state["state"], "").format(phase=phase, root=root)
    if state["state"] in ("missing", "unlabeled"):  # the primary error first; every known section still follows
        lines.append(why)
    if report["stale"]:
        lines.append(f"STALE: rows as of {report['read_at']}")
    if report["ready_source"] == "computed":
        lines.append("ready: computed (bd ready timed out)")
    if state["state"] == "closed":  # Rand: a closed phase shows the same table, to check it did not close early
        lines += [f"phase {phase} is closed (closed {state['closed_at']})", f"title: {state['title']}",
                  f"close reason: {state['close_reason']}"]
    if state["state"] == "undetermined":
        lines.append(why)
    # bd timeouts in practice come from host CPU load, so every alert prints directly under the host line (Rand).
    lines += [host.render(report["host"]), *alerts]
    lines.append(git.render(report["stack"]) if report["stack"] else "stack: ? (git unavailable)")
    if report["github"]:
        lines.append(github.render(report["github"]))
    width = max(len(label) for _, label, _ in QUEUES)
    lines += ["", f"  {'queue':{width}} {'count':>5}  next actor"]
    for key, label, actor in QUEUES:
        lines.append(f"  {label:{width}} {'?' if queues[key] is None else len(queues[key]):>5}  {actor}")
    for key, label, _ in QUEUES:
        if not queues[key] or (key == "not_ready" and not show_all):
            continue
        lines.extend((f"\n== {label} ({len(queues[key])})",))
        for row in queues[key]:
            lines.append(f"  {_short(row['id'], 44):44} {_short(str(row['assignee']), 10):10} {row['age']:>6}  {_short(str(row['detail'] or row['title']), 70)}")
    if queues["not_ready"] and not show_all:
        counts = Counter(row["kind"] for row in queues["not_ready"])
        summary = " | ".join(f"{counts[kind]} {kind}" for kind in ("sprint", "dev", "fix", "qa", "review", "other") if counts[kind])
        lines.append(f"\nbd not-ready: {summary}")
    return "\n".join(lines)


def main(args, *, repo_root: Path, now: datetime | None = None, **inject) -> int:
    """`inject` (runner, clock, collect_host, collect_git, collect_github) replaces the real sources in tests."""
    try:
        report = build(args, repo_root, now=now, **inject)
        if not args.json:
            print(render(report, args.all))
            return exit_code(report)
        state_file = Path(args.state_file) if args.state_file else repo_root / ".atm-bd" / "bead-queues" / f"{report['root']}.json"
        result = cron(report, state_file, args.min_age, now=now)
        if result:
            print(json.dumps(result, indent=1))
        return exit_code(report)
    except (QueueFailure, OSError, RuntimeError) as error:
        print(f"atm-bd queues: {error}", file=sys.stderr)
        return FAILED
