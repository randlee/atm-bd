"""Read-only phase queue report, backed by bounded bead and ATM reads."""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from itertools import takewhile
from pathlib import Path
from typing import Any

from . import command
from . import phase as config
from .collectors import atm, bd, git, github, host
from .command import CommandFailed, Err, Timeout
from .ready import edges

SCHEMA = "atm-bd-orchestration/bead-queues/v1"
# Owner, phase m: 0 complete, 3 partial, 2 nothing usable (no bead rows and atm failed).
COMPLETE, PARTIAL, FAILED = 0, 3, 2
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
# Queues that need no bead rows: ATM tasks and the git stack still count when bd list failed with no cache.
ROWLESS = {"in_flight", "task_stalled", "stack_incoherent"}
STALL_REMINDERS = 3
KINDS = "sprint:sprint group:sprint dev:dev fix:fix finding:fix qa:qa plan-review:review review:review"
NOT_READY_KINDS = {k: v for k, _, v in (pair.partition(":") for pair in KINDS.split())}


def _say(error: Any) -> str:
    """One line from a command.Error (phase file, code checkout): "`fix` " then what failed."""
    fix = " ".join(error.fix.split())
    prefix = f"`{fix}` " if fix else ""
    if isinstance(error, CommandFailed):
        words = " ".join(" ".join(w.split()) for w in takewhile(lambda part: not part.startswith("-"), error.argv))
        detail = next((" ".join(line.split()) for line in error.stderr.splitlines() if line.strip()), "no stderr")
        return f"{prefix}{words + ' ' if words else ''}[{error.code}] {detail}"
    if isinstance(error, Timeout):
        words = " ".join(" ".join(part.split()) for part in error.argv)
        return f"{prefix}{words + ' ' if words else ''}timeout after {error.seconds}s"
    detail = " ".join(error.detail.split())
    return f"{prefix}{error.kind}" + (f" {detail}" if detail else "")


class QueueFailure(Exception):
    """A failed or malformed source read; no partial report should be shown."""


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
    if minutes < 60:
        return f"{minutes}m"
    return f"{minutes // 60}h{minutes % 60:02d}" if minutes < 2880 else f"{minutes // 1440}d"


def _stage(bead: dict[str, Any]) -> str:
    labels = bead.get("labels") or []
    return next((label for label in labels if isinstance(label, str) and label.startswith("stage:")), "-")


def _meta(bead: dict[str, Any]) -> dict[str, Any]:
    metadata = bead.get("metadata")
    return metadata if isinstance(metadata, dict) else {}


def _not_ready_kind(bead: dict[str, Any]) -> str:
    keys = ("template_kind", "kind", "role")
    for value in (_stage(bead).removeprefix("stage:"), *(_meta(bead).get(key) for key in keys)):
        if isinstance(value, str) and value in NOT_READY_KINDS:
            return NOT_READY_KINDS[value]
    return "other"


def _resolve(args, repo_root: Path) -> tuple[str, str | None, Path]:
    if args.phase:
        result = config.phase_file(str(repo_root), args.phase)
        if isinstance(result, Err):
            raise QueueFailure(f"atm-bd queues --phase {args.phase}: {_say(result.error)}")
        code_repo = config.code_repository(repo_root, result.value.code_checkout)
        if isinstance(code_repo, Err):
            raise QueueFailure(f"atm-bd queues --phase {args.phase}: {_say(code_repo.error)}")
        return result.value.root_id, result.value.integration_branch, Path(code_repo.value)
    root = args.root
    phase = root.rsplit("-phase-", 1)[-1]
    if not phase or phase == root:
        raise QueueFailure(f"atm-bd queues --root {root}: root must be <prefix>-phase-<phase>: provide a phase root id")
    # The root row supplies the integration branch when --root bypasses the phase file.
    return root, None, repo_root


def build(args, repo_root: Path, *, now=None, runner=command.run_result, clock=time.monotonic) -> dict[str, Any]:
    """Read the phase's beads (bd collector) and ATM tasks once each and classify the phase."""
    now = now or datetime.now(UTC)
    root, integration_branch, code_root = _resolve(args, repo_root)
    phase = root.rsplit("-phase-", 1)[-1]
    # The phase decides the ATM team and identity, as in the console; the caller's ATM_TEAM and ATM_IDENTITY never do.
    caller = config.phase_caller(repo_root, phase)
    if isinstance(caller, Err):
        raise QueueFailure(f"atm-bd queues: {_say(caller.error)}")
    team, lead = caller.value.team, caller.value.lead
    timeout = args.timeout
    # Owner: a hook has 2.5 s and a cron 30 s, so the caller sets the deadline from its own context.
    deadline = clock() + timeout
    # #609, owner: collectors in parallel so one slow source never hides the others. git needs the start commit;
    # owner 12-20: "Isn't this in cache after first run": the start never changes once a phase starts, so with a
    # cache file git reads it there and runs beside bd; only with no cache file does the stack task wait for bd.
    cache = bd._cached(repo_root / ".atm-bd" / "bead-queues" / f"{root}.beads.json")
    pool = ThreadPoolExecutor(4)
    bd_future = pool.submit(bd.collect, phase, root, repo_root, timeout, runner, now, deadline)
    atm_future = pool.submit(atm.collect, phase, team, lead, repo_root, runner=runner)
    host_future = pool.submit(host.collect, list(dict.fromkeys([repo_root, code_root])))
    stack_future = pool.submit(_stack, cache or bd_future, root, integration_branch, code_root, args.stack, runner)
    pool.shutdown(wait=True)
    data = bd_future.result().data
    rows: list[dict[str, Any]] | None = data["rows"]
    by_id = {bead["id"]: bead for bead in rows or []}
    root_row = by_id.get(root) or data["root_row"] or {}
    ready: set[str] = data["ready"] or set()
    # #609: every bd problem is a line with its fix; the rest of the report still prints.
    alerts = {"missing": f"phase {phase} has no root bead {root}: pour it, or restore it if it was removed"}
    alerts["unlabeled"] = f"root bead {root} lacks phase-{phase}: run bd update {root} --add-label phase-{phase}"
    alerts["undetermined"] = f"root bead {root} not checked in time: it is missing or lacks phase-{phase}; "
    alerts["undetermined"] += f"check with bd show {root}"
    header = [alerts[data["root"]]] if data["root"] in alerts else []
    if root_row.get("status") == "closed":
        # Owner, rule 13: closed phases show the same information, e.g. to check one was not closed prematurely.
        header += [f"phase {phase} is closed (closed {root_row.get('closed_at')})", f"title: {root_row.get('title')}"]
        header.append(f"close reason: {root_row.get('close_reason')}")
    if isinstance(stale := data["stale"], int):  # REQ-ABD-0093: compact age, integer floor
        stale = f"{stale}s" if stale < 60 else f"{stale // 60}m" if stale < 3600 else f"{stale // 3600}h"
    notes = [f"STALE {stale}: bead rows as of {data['read_at']} (bd list failed)"] if stale is not None else []
    if data["ready_source"] == "computed" and data["ready"] is not None:
        notes.append("ready: computed (bd ready timed out or failed)")
    notes += [_failed(failure) for failure in data["failures"]]
    integration_branch = integration_branch or _meta(root_row).get("integration_branch")
    # #609, owner: "the 'atm-bd queues' is required to always return an actionable result": an atm failure is the
    # atm line with its fix and no task rows, never a raise.
    tasks = atm_future.result()
    task_by_id = {} if tasks.failure else {task["task_id"]: task for task in tasks.data["tasks"]}
    atm_note = _failed(tasks.failure) if tasks.failure else f"atm: {len(task_by_id)} tasks · cron {tasks.data['cron']}"

    children: dict[str, list[dict[str, Any]]] = {}
    for bead in by_id.values():
        parent = bead.get("parent")
        if isinstance(parent, str) and parent and bead.get("status") != "closed":
            children.setdefault(parent, []).append(bead)
    scope = set(by_id) - {root}

    queues: dict[str, list[dict[str, Any]]] = {key: [] for key, _, _ in QUEUES}

    def add(key: str, bead: dict[str, Any], when: str | None, detail: str = "") -> None:
        row = {"queue": key, "id": bead["id"], "stage": _stage(bead).removeprefix("stage:")}
        row |= {"status": bead.get("status", "unknown"), "assignee": bead.get("assignee") or "-"}
        row |= {"priority": bead.get("priority"), "since": when, "age": age(when, now), "title": bead.get("title", "")}
        queues[key].append(row | {"detail": detail} | ({"kind": _not_ready_kind(bead)} if key == "not_ready" else {}))

    for task_id, task in task_by_id.items():
        # With no rows, a task of this phase is known by its id alone: "<root>." (owner, layer 5).
        bead = by_id.get(task_id) if task_id in scope else None
        if rows is None and task_id.startswith(f"{root}."):
            bead = {"id": task_id}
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
        state, assignee, reminders = task.get("state"), task.get("assignee"), task.get("reminder_count", 0)
        add(key, bead, when, f"task {state}, assignee {assignee}, {reminders} reminders")

    for bead_id in sorted(scope):
        bead = by_id[bead_id]
        stage, meta, status = _stage(bead), _meta(bead), bead.get("status")
        # Rows come from list --all: a closed bead takes no queue except task_bead_closed.
        if stage == "stage:stack" or bead_id in task_by_id or status == "closed":
            continue
        open_children = children.get(bead_id, [])
        since = bead.get("updated_at") or bead.get("created_at")
        if stage == "stage:sprint" and not open_children:
            add("container_closable", bead, since, "no open children")
            continue
        if status == "in_progress":
            add("claimed_no_task", bead, bead.get("started_at") or bead.get("updated_at"))
            continue
        if status != "open" or bead_id not in ready:
            blockers = [d["depends_on_id"] for d in edges(bead, by_id, "blocks")]
            blockers = [b for b in blockers if by_id[b].get("status") not in (None, "closed")]
            add("not_ready", bead, since, "blocked by " + ",".join(blockers) if blockers else f"status {status}")
            continue
        if open_children:
            add("not_ready", bead, since, "open children " + ",".join(child["id"] for child in open_children[:3]))
        elif stage == "stage:plan-review":
            add("needs_plan_review", bead, since)
        elif stage == "stage:dev":
            add("needs_dev", bead, since, f"difficulty {meta.get('difficulty', '-')}")
        elif stage == "stage:fix":
            ref, round_, by = (meta.get(k, "-") for k in ("finding_ref", "round", "filed_by"))
            add("needs_fix", bead, since, f"{ref} round {round_} filed by {by}")
        elif stage == "stage:qa":
            add("needs_qa", bead, since)
        elif stage == "stage:finding":
            key = "minor_backlog" if str(meta.get("severity", "")).lower() == "minor" else "needs_finding_fix"
            add(key, bead, since, f"{meta.get('severity', '-')} by {meta.get('reviewer', '-')}")
        else:
            add("ready_other", bead, since)

    stack_note, hub, stack_failed = "no integration_branch: stack not checked", None, False
    if (stack := stack_future.result()) is not None:
        trunk, found, hub = stack
        stack_failed = bool(found.failure) or bool(hub and hub.failure)
        stack_note = _failed(found.failure) if found.failure else _stack_line(trunk, found.data)
        for i, issue in enumerate([] if found.failure else found.data["issues"], 1):
            row = {"queue": "stack_incoherent", "id": f"stack:{trunk}:{i}", "stage": "stack", "status": "open"}
            row |= {"assignee": "-", "priority": None, "since": None, "age": age(None, now)}
            queues["stack_incoherent"].append(row | {"title": f"stack on {trunk}", "detail": issue})
        hub = hub and (_failed(hub.failure) if hub.failure else _github_lines(hub.data))
    # Owner: a host line on every run, each alert under it.
    hosted = host_future.result()
    host_lines = [_host_line(hosted.data), *([_failed(hosted.failure)] if hosted.failure else [])]
    # Owner, phase m: partial on any collector failure, STALE rows, computed readiness, or a root that is not ok.
    partial = data["failures"] or stale is not None or data["ready_source"] == "computed" or data["root"] != "ok"
    partial = partial or tasks.failure or hosted.failure or stack_failed
    status = FAILED if rows is None and tasks.failure else PARTIAL if partial else COMPLETE
    for queue_rows in queues.values():
        queue_rows.sort(key=lambda row: (row["priority"] if row["priority"] is not None else 9, row["id"]))
    report = {"schema": SCHEMA, "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "root": root}
    report |= {"integration_branch": integration_branch, "stack": stack_note, "atm": atm_note, "host": host_lines}
    report |= {"github": hub, "queues": queues, "header": header, "notes": notes, "rows_unknown": rows is None}
    return report | {"exit": status}


def _stack(source, root: str, integration_branch: str | None, repo: Path, with_github: bool, runner):
    """(trunk, git Result, github Result or None) for the phase's integration branch; None without one.

    source is the cache file's {rows} (no wait) or bd's future (waits for bd's rows)."""
    data = source if isinstance(source, dict) else source.result().data
    by_id = {bead["id"]: bead for bead in data["rows"] or []}
    root_row = by_id.get(root) or data.get("root_row") or {}
    trunk = integration_branch or _meta(root_row).get("integration_branch")
    if not trunk:
        return None
    # The owner: "start w/ git query of branches 'based' on specified integration branch": git runs on every queues run.
    end_rows = (bead for bid, bead in by_id.items() if bid.startswith(f"{root}.end-"))
    start = _meta(root_row).get("base") or next(
        (_meta(bead)["base_commit"] for bead in end_rows if _meta(bead).get("base_commit")), None
    )
    found = git.collect(str(trunk), "origin/develop", repo, runner=runner, start=start)
    # Owner: --stack stays; it selects the github collector (the PRs of the layers git found).
    if not with_github or found.failure:
        return str(trunk), found, None
    layers = [x["branch"] for x in found.data["layers"]]
    return str(trunk), found, github.collect(str(trunk), layers, repo, runner=runner)


# Layer 9, owner: "clean the collectors": collectors return data; every printed line is formatted below.
def _failed(failure) -> str:
    return f"{failure.source} read failed: {failure.error}; {failure.fix}"


def _host_line(data: dict[str, Any]) -> str:
    load = data["load"]
    parts = ["load n/a" if load is None else f"load {load:.1f} on {data['cores']} cores ({data['load_pct']}%)"]
    for free, total in ((d["free_bytes"], d["total_bytes"]) for d in data["disks"]):
        parts.append(f"disk {free / 1e9:.1f} GB free of {total / 1e9:.0f} GB ({free / total:.0%})")
    return "host: " + " · ".join(parts)


def _stack_line(trunk: str, data: dict[str, Any]) -> str:
    issues, state = len(data["issues"]), f"landed at {data['landing'][:8]}" if data["landing"] else "open"
    merged = f"{len(data['merged'])} merged · {issues} issue{'s' * (issues != 1)}"
    return f"{len(data['layers'])} layers on {trunk} ({state}, git) · {merged}"


def _github_lines(data: dict[str, Any]) -> str:
    if data["mode"] != "github":
        return "github: not a github.com origin"
    lines = [f"github: {len(data['prs'])} PRs · {len(data['issues'])} issues"]
    lines += [
        f"  #{pr['number']} {b} -> {pr['base']}{'' if pr['base_ok'] else ' (wrong base)'}"
        for b, pr in data["prs"].items()
    ]
    return "\n".join(lines + [f"  ! {issue}" for issue in data["issues"]])


def cron(
    report: dict[str, Any], state_file: Path, min_age: int, *, now: datetime | None = None
) -> dict[str, Any] | None:
    try:
        seen = set(json.loads(state_file.read_text(encoding="utf-8")).get("reported", []))
    except FileNotFoundError:
        seen = set()
    except (OSError, ValueError, AttributeError) as error:
        raise QueueFailure(f"{state_file}: {error}: repair or remove the queue state file") from error
    now = now or datetime.now(UTC)
    present, new_rows = set(), []
    for row in (row for key, rows in report["queues"].items() if key not in QUIET for row in rows):
        entered = _timestamp(row["since"])
        if not (min_age > 0 and entered is not None and now - entered < timedelta(minutes=min_age)):
            present.add(identity := f"{row['queue']}:{row['id']}")
            new_rows += [] if identity in seen else [row]
    state_file.parent.mkdir(parents=True, exist_ok=True)
    if state_file.parent.name == "bead-queues" and not (state_file.parent / ".gitignore").exists():
        (state_file.parent / ".gitignore").write_text("*\n", encoding="utf-8")
    state_file.write_text(json.dumps({"schema": SCHEMA, "reported": sorted(present)}, indent=1) + "\n", "utf-8")
    if not new_rows:
        return None
    labels = {key: (label, actor) for key, label, actor in QUEUES}
    for row in new_rows:
        row["label"], row["next_actor"] = labels[row["queue"]]
    keys = ("schema", "generated_at", "root", "integration_branch", "stack")
    return {key: report[key] for key in keys} | {"rows": new_rows}


def _short(text: str, size: int) -> str:
    return text if len(text) <= size else text[: size - 1] + "…"


def render(report: dict[str, Any], show_all: bool) -> str:
    queues = report["queues"]
    lines = [
        f"Bead queues · descendants of {report['root']} · {report['generated_at']}",
        *report["host"],
        *report["header"],
        f"stack: {report['stack']}",
        *([report["github"]] if report["github"] else []),
        report["atm"],
        *report["notes"],
        "",
        f"  {'queue':42} {'count':>5}  next actor",
    ]
    for key, label, actor in QUEUES:
        count = "?" if report["rows_unknown"] and key not in ROWLESS else len(queues[key])
        lines.append(f"  {label:42} {count:>5}  {actor}")
    for key, label, _ in QUEUES:
        if not queues[key] or (key == "not_ready" and not show_all):
            continue
        lines.append(f"\n== {label} ({len(queues[key])})")
        for row in queues[key]:
            who, what = _short(str(row["assignee"]), 10), _short(str(row["detail"] or row["title"]), 70)
            lines.append(f"  {_short(row['id'], 44):44} {who:10} {row['age']:>6}  {what}")
    if queues["not_ready"] and not show_all:
        counts = Counter(row["kind"] for row in queues["not_ready"])
        kinds = ("sprint", "dev", "fix", "qa", "review", "other")
        lines.append("\nbd not-ready: " + " | ".join(f"{counts[kind]} {kind}" for kind in kinds if counts[kind]))
    return "\n".join(lines)


def main(args, *, repo_root: Path, runner=command.run_result, now: datetime | None = None) -> int:
    try:
        report = build(args, repo_root, now=now, runner=runner)
        if not args.json:
            print(render(report, args.all))
            return report["exit"]
        state_file = Path(args.state_file or repo_root / ".atm-bd" / "bead-queues" / f"{report['root']}.json")
        if result := cron(report, state_file, args.min_age, now=now):
            print(json.dumps(result, indent=1))
        return report["exit"]
    except (QueueFailure, OSError, RuntimeError) as error:
        print(f"atm-bd queues: {error}", file=sys.stderr)
        return FAILED
