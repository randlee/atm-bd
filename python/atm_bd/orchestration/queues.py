"""Read-only phase queue report. The collectors run in parallel and each fails alone; queues then classifies the
rows and renders. Readiness is the bd collector's answer (bd ready, or ready_ids when bd ready failed); queues
computes none itself."""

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

from atm_bd.collectors import Failure, atm, bd, git, github, host

from . import command, config
from .result import Err

SCHEMA = "atm-bd-orchestration/bead-queues/v1"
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
# Queues counted from ATM tasks alone (task ids start with "<root>."), so they survive a bd failure.
ATM_ONLY = {"in_flight", "task_stalled"}
NEEDS_ATM = ATM_ONLY | {"task_bead_closed", "claimed_no_task"}
OPEN_TASK = {"assigned", "active"}
STALL_REMINDERS = 3
NOT_READY_KINDS = {
    "sprint": "sprint",
    "group": "sprint",
    "dev": "dev",
    "fix": "fix",
    "finding": "fix",
    "qa": "qa",
    "plan-review": "review",
    "review": "review",
}


class QueueFailure(Exception):
    """The phase cannot be read at all (phase file); nothing else is shown."""


def _timestamp(value: str | None) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value or "")
    except (TypeError, ValueError):
        return None
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def age(value: str | None, now: datetime) -> str:
    stamp = _timestamp(value)
    if stamp is None:
        return "-"
    minutes = int((now - stamp).total_seconds() // 60)
    if minutes < 60:
        return f"{minutes}m"
    return f"{minutes // 60}h{minutes % 60:02d}" if minutes < 2880 else f"{minutes // 1440}d"


def _stage(bead: dict[str, Any]) -> str:
    return next((label for label in bead.get("labels") or [] if str(label).startswith("stage:")), "-")


def _meta(bead: dict[str, Any] | None) -> dict[str, Any]:
    metadata = (bead or {}).get("metadata")
    return metadata if isinstance(metadata, dict) else {}


def _not_ready_kind(bead: dict[str, Any]) -> str:
    metadata = _meta(bead)
    for value in (_stage(bead).removeprefix("stage:"), metadata.get("template_kind"), metadata.get("role")):
        if isinstance(value, str) and value in NOT_READY_KINDS:
            return NOT_READY_KINDS[value]
    return "other"


def _phase(repo_root: Path, phase: str) -> dict[str, Any]:
    """The phase file's root, ATM caller, integration and base branches, and code checkout."""
    path = repo_root / ".atm-bd" / f"phase-{phase}.toml"
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise QueueFailure(f"{path}: {error}: commit a valid phase file, or pass the right phase") from error
    root = raw.get("root")
    if not isinstance(root, str) or not root.endswith(f"-phase-{phase}"):
        raise QueueFailure(f"{path}: root {root!r}: set root to <prefix>-phase-{phase}")
    caller = config.phase_caller(repo_root, phase)
    if isinstance(caller, Err):
        raise QueueFailure(f"{path}: {caller.error.kind}: {caller.error.fix}")
    checkout = raw.get("code_checkout")
    return {
        "root": root,
        "team": caller.value.team,
        "lead": caller.value.lead,
        "integration_branch": raw.get("integration_branch"),
        "base_branch": raw.get("base_branch") or "origin/develop",
        "code_root": repo_root / checkout if isinstance(checkout, str) and checkout else repo_root,
    }


def _start(rows: list[dict[str, Any]] | None, root: str) -> str | None:
    """The phase's recorded start commit: the root's metadata.base, else a phase-end bead's metadata.base_commit."""
    rows = rows or []
    base = next((_meta(row).get("base") for row in rows if row["id"] == root), None)
    ends = (_meta(row).get("base_commit") for row in rows if row["id"].startswith(f"{root}.end-"))
    return base or next((value for value in ends if value), None)


def _root_state(root: str, beads: dict[str, Any], repo: Path, runner, timeout_s: float):
    """open, closed (with title, closed_at, close_reason), missing, unlabeled or undetermined; unknown without fresh
    rows. A root absent from a fresh bd list costs one `bd show` (the only way to tell missing from unlabeled),
    started only if time remains before the overall deadline."""
    rows = beads["rows"]
    row = next((row for row in rows or [] if row["id"] == root), None)
    if row is None and (rows is None or beads["stale"]):
        return {"state": "unknown"}
    if row is None and timeout_s <= 0:
        return {"state": "undetermined"}
    if row is None:
        argv = ["bd", "--readonly", "show", root, "--json"]
        done = runner(argv, "check bd doctor", cwd=repo, env=command.repo_env(), timeout_s=timeout_s)
        if isinstance(done, Err):
            return {"state": "missing" if "not found" in getattr(done.error, "stderr", "") else "unknown"}
        try:
            return {"state": "unlabeled" if json.loads(done.value.stdout or "[]") else "missing"}
        except ValueError:
            return {"state": "unknown"}
    keys = ("title", "closed_at", "close_reason")
    return {"state": "closed" if row.get("status") == "closed" else "open"} | {key: row.get(key) for key in keys}


def classify(rows, ready, tasks, root: str, now: datetime) -> dict[str, list[dict[str, Any]] | None]:
    """Each bead (or, with rows None, each phase task) into its queue; a queue its source cannot fill is None."""
    queues: dict[str, Any] = {key: [] for key, _, _ in QUEUES}
    by_id = {row["id"]: row for row in rows or []}

    def add(key: str, bead: dict[str, Any], when: str | None, detail: str = "") -> None:
        row = {
            "queue": key,
            "id": bead["id"],
            "stage": _stage(bead).removeprefix("stage:"),
            "status": bead.get("status", "unknown"),
            "assignee": bead.get("assignee") or "-",
            "priority": bead.get("priority"),
            "since": when,
            "age": age(when, now),
            "title": bead.get("title", ""),
            "detail": detail,
        }
        if key == "not_ready":
            row["kind"] = _not_ready_kind(bead)
        queues[key].append(row)

    phase_tasks = {
        t["task_id"]: t for t in tasks or [] if t["task_id"].startswith(f"{root}.") and t.get("state") in OPEN_TASK
    }
    for task_id, task in phase_tasks.items():
        bead = by_id.get(task_id) if rows is not None else {"id": task_id, "assignee": task.get("assignee")}
        if bead is None or _stage(bead) == "stage:stack":
            continue
        key = "task_bead_closed" if bead.get("status") == "closed" else "in_flight"
        if (
            key == "in_flight"
            and task.get("state") == "active"
            and (task.get("reminder_count") or 0) >= STALL_REMINDERS
        ):
            key = "task_stalled"
        when = bead.get("closed_at") if key == "task_bead_closed" else task.get("assigned_at")
        reminders = task.get("reminder_count", 0)
        add(key, bead, when, f"task {task.get('state')}, assignee {task.get('assignee')}, {reminders} reminders")

    children: dict[str, list[dict[str, Any]]] = {}
    for row in rows or []:
        if row.get("parent"):
            children.setdefault(row["parent"], []).append(row)
    for bead_id in sorted(by_id):
        bead = by_id[bead_id]
        stage, metadata = _stage(bead), _meta(bead)
        if bead_id == root or bead.get("status") == "closed" or stage == "stage:stack" or bead_id in phase_tasks:
            continue
        open_children = [child["id"] for child in children.get(bead_id, []) if child.get("status") != "closed"]
        since = bead.get("updated_at") or bead.get("created_at")
        if children.get(bead_id) and not open_children:
            add("container_closable", bead, since, "no open children")
        elif bead.get("status") == "in_progress":
            add("claimed_no_task", bead, bead.get("started_at") or bead.get("updated_at"))
        elif bead_id not in ready:
            add("not_ready", bead, since, f"status {bead.get('status')}, not in bd ready")
        elif open_children:
            add("not_ready", bead, since, "open children " + ",".join(open_children[:3]))
        elif stage == PLAN_REVIEW:
            add("needs_plan_review", bead, since)
        elif stage == "stage:dev":
            add("needs_dev", bead, since, f"difficulty {metadata.get('difficulty', '-')}")
        elif stage == "stage:fix":
            ref, rnd, by = (metadata.get(key, "-") for key in ("finding_ref", "round", "filed_by"))
            add("needs_fix", bead, since, f"{ref} round {rnd} filed by {by}")
        elif stage == QA:
            add("needs_qa", bead, since)
        elif stage == FINDING:
            key = "minor_backlog" if str(metadata.get("severity", "")).lower() == "minor" else "needs_finding_fix"
            add(key, bead, since, f"{metadata.get('severity', '-')} by {metadata.get('reviewer', '-')}")
        else:
            add("ready_other", bead, since)
    for key in queues:
        if (rows is None and key not in ATM_ONLY | {"stack_incoherent"}) or (tasks is None and key in NEEDS_ATM):
            queues[key] = None
        else:
            queues[key].sort(key=lambda row: (row["priority"] if row["priority"] is not None else 9, row["id"]))
    return queues


def build(
    args,
    repo_root: Path,
    *,
    now: datetime | None = None,
    runner=command.run,
    collect_host=host.collect,
    clock=time.monotonic,
):
    """Run the collectors (git waits only for bd, which records the phase's start commit) and classify."""
    now = now or datetime.now(UTC)
    deadline = clock() + args.timeout
    phase = _phase(repo_root, args.phase)
    root, code_root = phase["root"], phase["code_root"]
    trunk = phase["integration_branch"]
    trunk = trunk if not trunk or trunk.startswith("origin/") else f"origin/{trunk}"

    def stack(beads):
        if not trunk:
            return Failure("git", "no integration_branch in the phase file", "add integration_branch to it"), None
        # The git reads run now; only a landed trunk's classification waits for bd's rows (fresh, else cached).
        found = git.collect(
            trunk, phase["base_branch"], code_root, runner, start=lambda: _start(beads.result().data["rows"], root)
        )
        if found.failure:
            return found, None
        names = [layer["branch"] for layer in found.data["layers"]]
        return found, github.collect(trunk, names, code_root, runner)

    with ThreadPoolExecutor(4) as pool:
        beads = pool.submit(bd.collect, args.phase, root, repo_root, args.timeout, runner, now, deadline, clock)
        tasks = pool.submit(atm.collect, args.phase, phase["team"], phase["lead"], repo_root, runner)
        hosted = pool.submit(collect_host, list(dict.fromkeys([repo_root, code_root])))
        stacked = pool.submit(stack, beads)
    beads, tasks, hosted, (stacked, hub) = beads.result(), tasks.result(), hosted.result(), stacked.result()
    failures = beads.data["failures"] + [r.failure for r in (tasks, hosted, hub) if r and r.failure]
    if isinstance(stacked, Failure):
        failures.append(stacked)
    elif stacked.failure:
        failures.append(stacked.failure)
    rows = beads.data["rows"]
    task_rows = tasks.data["tasks"] if tasks.data else None
    queues = classify(rows, beads.data["ready"] or set(), task_rows, root, now)
    git_data = getattr(stacked, "data", None)
    hub_data = hub.data if hub and hub.data and hub.data["mode"] == "github" else None
    issues = (git_data or {}).get("issues", []) + (hub_data or {}).get("issues", [])
    if issues:
        title, detail = f"stack on {trunk}", "; ".join(issues)
        row = {"queue": "stack_incoherent", "id": f"stack:{trunk}", "stage": "stack", "status": "open"}
        row |= {"assignee": "-", "priority": None, "since": None, "age": "-", "title": title, "detail": detail}
        queues["stack_incoherent"] = [row]
    return {
        "schema": SCHEMA,
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "phase": args.phase,
        "root": root,
        "root_state": _root_state(root, beads.data, repo_root, runner, bd.remaining(args.timeout, deadline, clock)),
        "integration_branch": trunk,
        "read_at": beads.data["read_at"],
        "stale": beads.data["stale"],
        "ready_source": beads.data["ready_source"] if rows is not None else None,
        "cron": (tasks.data or {}).get("cron"),
        "host": hosted.data,
        "stack": git_data,
        "github": hub_data,
        "queues": queues,
        "unavailable": [asdict(failure) for failure in failures],
    }


def exit_code(report: dict[str, Any]) -> int:
    if report["root_state"]["state"] in ("missing", "unlabeled", "undetermined"):
        return FAILED
    if report["queues"]["needs_dev"] is None and report["queues"]["in_flight"] is None:
        return FAILED
    return PARTIAL if report["unavailable"] else COMPLETE


def cron(report: dict[str, Any], state_file: Path, min_age: int, *, now: datetime | None = None):
    """Rows that entered a queue since the last run, plus every unavailable source. An unread queue keeps its
    previously reported rows, so it never reads as "no new rows"."""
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
        if rows is None:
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
    state_file.write_text(json.dumps({"schema": SCHEMA, "reported": sorted(present)}, indent=1) + "\n", "utf-8")
    if not new_rows and not report["unavailable"]:
        return None
    labels = {key: (label, actor) for key, label, actor in QUEUES}
    for row in new_rows:
        row["label"], row["next_actor"] = labels[row["queue"]]
    keys = ("schema", "generated_at", "root", "integration_branch", "unavailable")
    return {key: report[key] for key in keys} | {"rows": new_rows}


def _short(text: str, size: int) -> str:
    return text if len(text) <= size else text[: size - 1] + "…"


def render(report: dict[str, Any], show_all: bool) -> str:
    queues, phase, root, state = report["queues"], report["phase"], report["root"], report["root_state"]
    lines = [f"Bead queues · descendants of {root} · {report['generated_at']}"]
    if report["stale"]:
        lines.append(f"STALE: rows as of {report['read_at']}")
    if report["ready_source"] == "computed":
        lines.append("ready: computed (bd ready timed out)")
    if state["state"] == "closed":
        lines += [f"phase {phase} is closed (closed {state['closed_at']})", f"title: {state['title']}"]
        lines.append(f"close reason: {state['close_reason']}")
        if report["cron"] == "running":
            lines.append(f"hooks/cron still active: atm-bd stop --phase {phase}")
    # bd timeouts in practice come from host CPU load, so every alert prints directly under the host line.
    lines.append(host.render(report["host"]))
    lines += [f"  ! {f['source']}: {f['error']} -> {f['fix']}" for f in report["unavailable"]]
    if state["state"] == "missing":
        return "\n".join([*lines, f"phase {phase} has no root bead {root}: pour it, or restore it if it was removed"])
    if state["state"] == "undetermined":
        why = f"root {root} is not in the phase-{phase} rows and no time remained to ask bd why"
        fixes = (
            f"if it was never poured, pour it; if it lacks the label, run bd update {root} --add-label phase-{phase}"
        )
        return "\n".join([*lines, f"{why}: {fixes}"])
    if state["state"] == "unlabeled":
        return "\n".join(
            [*lines, f"root {root} lacks label phase-{phase}: run bd update {root} --add-label phase-{phase}"]
        )
    lines.append(git.render(report["stack"]) if report["stack"] else "stack: ? (git unavailable)")
    if report["github"]:
        lines.append(github.render(report["github"]))
    lines += ["", f"  {'queue':52} {'count':>5}  next actor"]
    lines += [f"  {label:52} {'?' if queues[k] is None else len(queues[k]):>5}  {actor}" for k, label, actor in QUEUES]
    for key, label, _ in QUEUES:
        if not queues[key] or (key == "not_ready" and not show_all):
            continue
        lines.append(f"\n== {label} ({len(queues[key])})")
        for row in queues[key]:
            text = _short(str(row["detail"] or row["title"]), 70)
            lines.append(f"  {_short(row['id'], 44):44} {_short(str(row['assignee']), 10):10} {row['age']:>6}  {text}")
    if queues["not_ready"] and not show_all:
        counts = Counter(row["kind"] for row in queues["not_ready"])
        kinds = ("sprint", "dev", "fix", "qa", "review", "other")
        lines.append("\nbd not-ready: " + " | ".join(f"{counts[kind]} {kind}" for kind in kinds if counts[kind]))
    return "\n".join(lines)


def main(args, *, repo_root: Path, now: datetime | None = None, **inject) -> int:
    """`inject` (runner, collect_host, clock) replaces the real sources in tests."""
    try:
        report = build(args, repo_root, now=now, **inject)
        if not args.json:
            print(render(report, args.all))
            return exit_code(report)
        state_file = Path(args.state_file or repo_root / ".atm-bd" / "bead-queues" / f"{report['root']}.json")
        if result := cron(report, state_file, args.min_age, now=now):
            print(json.dumps(result, indent=1))
        return exit_code(report)
    except (QueueFailure, OSError) as error:
        print(f"atm-bd queues: {error}", file=sys.stderr)
        return FAILED
