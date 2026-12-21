"""Read-only phase queue report, backed by bounded bead and ATM reads."""

from __future__ import annotations

import json
import sys
import time
import tomllib
from collections import Counter
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from . import command
from . import phase as config
from .collectors import atm, bd, git, github, host
from .command import Err

SCHEMA = "atm-bd-orchestration/bead-queues/v1"
# Owner, phase m: 0 complete, 3 partial, 2 nothing usable (no bead rows and atm failed).
COMPLETE, PARTIAL, FAILED = 0, 3, 2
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
# Queues that need no bead rows: ATM tasks and the git stack still count when bd list failed with no cache.
ROWLESS = {"in_flight", "task_stalled", "stack_incoherent"}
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


# Phase m: error_message and _command_words moved here from orchestration/log.py (queues is the only caller).
def error_message(error: Mapping[str, object]) -> str:
    """Compose one useful, single-line message from a structured boundary error."""
    kind = str(error.get("kind", "error"))
    fix = " ".join(str(error.get("fix", "")).split())
    prefix = f"`{fix}` " if fix else ""
    argv_value = error.get("argv", ())
    argv = tuple(str(part) for part in argv_value) if isinstance(argv_value, (list, tuple)) else ()
    if kind == "command_failed":
        command = _command_words(argv)
        stderr_lines = str(error.get("stderr", "")).splitlines()
        detail = next((" ".join(line.split()) for line in stderr_lines if line.strip()), "no stderr")
        command_detail = f"{command} " if command else ""
        return f"{prefix}{command_detail}[{error.get('code', '?')}] {detail}"
    if kind == "timeout":
        command = " ".join(" ".join(part.split()) for part in argv)
        command_detail = f"{command} " if command else ""
        return f"{prefix}{command_detail}timeout after {error.get('seconds', '?')}s"
    if kind == "parse_failed":
        source = " ".join(str(error.get("source", "")).split())
        message = " ".join(str(error.get("message", "")).split())
        detail = f"{source}: {message}" if source and message else source or message
        return f"{prefix}{kind}" + (f" {detail}" if detail else "")
    detail_value = next((error[key] for key in ("message", "what", "path", "key", "source") if error.get(key)), None)
    detail = " ".join(str(detail_value).split()) if detail_value is not None else None
    if kind == "rejected" and error.get("status") is not None:
        detail = f"HTTP {error['status']}" + (f": {detail}" if detail else "")
    return f"{prefix}{kind}" + (f" {detail}" if detail else "")


def _command_words(argv: tuple[str, ...]) -> str:
    words = []
    for part in argv:
        if part.startswith("-"):
            break
        words.append(part)
    return " ".join(" ".join(word.split()) for word in words)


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
    return (
        f"{minutes}m"
        if minutes < 60
        else f"{minutes // 60}h{minutes % 60:02d}"
        if minutes < 2880
        else f"{minutes // 1440}d"
    )


def _stage(bead: dict[str, Any]) -> str:
    return next(
        (label for label in bead.get("labels") or [] if isinstance(label, str) and label.startswith("stage:")), "-"
    )


def _meta(bead: dict[str, Any]) -> dict[str, Any]:
    metadata = bead.get("metadata")
    return metadata if isinstance(metadata, dict) else {}


def _not_ready_kind(bead: dict[str, Any]) -> str:
    metadata = _meta(bead)
    for value in (
        _stage(bead).removeprefix("stage:"),
        metadata.get("template_kind"),
        metadata.get("kind"),
        metadata.get("role"),
    ):
        if isinstance(value, str) and value in NOT_READY_KINDS:
            return NOT_READY_KINDS[value]
    return "other"


def _resolve(args, repo_root: Path) -> tuple[str, str | None, Path, str | None]:
    if args.phase:
        result = config.phase_file(str(repo_root), args.phase)
        if isinstance(result, Err):
            raise QueueFailure(f"atm-bd queues --phase {args.phase}: {error_message(asdict(result.error))}")
        code_repo = config.code_repository(repo_root, result.value.code_checkout)
        if isinstance(code_repo, Err):
            raise QueueFailure(f"atm-bd queues --phase {args.phase}: {error_message(asdict(code_repo.error))}")
        phase_path = repo_root / ".atm-bd" / f"phase-{args.phase}.toml"
        try:
            integration_branch = tomllib.loads(phase_path.read_text(encoding="utf-8")).get("integration_branch")
        except (OSError, tomllib.TOMLDecodeError) as error:
            raise QueueFailure(f"{phase_path}: {error}: repair the phase file") from error
        return result.value.root_id, integration_branch, Path(code_repo.value[0]), code_repo.value[1]
    root = args.root
    phase = root.rsplit("-phase-", 1)[-1]
    if not phase or phase == root:
        raise QueueFailure(f"atm-bd queues --root {root}: root must be <prefix>-phase-<phase>: provide a phase root id")
    # The root row supplies the integration branch when --root bypasses the phase file.
    return root, None, repo_root, None


def _valid_id(row: dict[str, Any], command_name: str) -> str:
    value = row.get("id")
    if not isinstance(value, str) or not value:
        raise QueueFailure(f"{command_name}: every bead row must have a nonempty id: repair its JSON output")
    return value


def build(
    args, repo_root: Path, *, now: datetime | None = None, runner=command.run_result, clock=time.monotonic
) -> dict[str, Any]:
    """Read the phase's beads (bd collector) and ATM tasks once each and classify the phase."""
    now = now or datetime.now(UTC)
    root, integration_branch, code_root, _ = _resolve(args, repo_root)
    phase = root.rsplit("-phase-", 1)[-1]
    # The phase decides the ATM team and identity, as in the console; the caller's ATM_TEAM and ATM_IDENTITY never do.
    caller = config.phase_caller(repo_root, phase)
    if isinstance(caller, Err):
        raise QueueFailure(f"atm-bd queues: {error_message(asdict(caller.error))}")
    team, lead = caller.value.team, caller.value.lead
    timeout = args.timeout
    # Owner: a hook has 2.5 s and a cron 30 s, so the caller sets the deadline from its own context.
    deadline = clock() + timeout
    # #609, owner: collectors in parallel so one slow source never hides the others. git needs the start commit;
    # owner 12-20: "Isn't this in cache after first run": the start never changes once a phase starts, so with a
    # cache file git reads it there and runs beside bd; only with no cache file does the stack task wait for bd.
    cache = bd._cached(repo_root / ".atm-bd" / "bead-queues" / f"{root}.beads.json")
    pool = ThreadPoolExecutor(4)
    bd_future = pool.submit(
        bd.collect, phase, root, repo_root, timeout_s=timeout, runner=runner, now=now, deadline=deadline
    )
    atm_future = pool.submit(atm.collect, phase, team, lead, repo_root, runner=runner)
    host_future = pool.submit(host.collect, list(dict.fromkeys([repo_root, code_root])))
    stack_future = pool.submit(_stack, cache or bd_future, root, integration_branch, code_root, args.stack, runner)
    pool.shutdown(wait=True)
    beads = bd_future.result()
    data = beads.data
    rows: list[dict[str, Any]] | None = data["rows"]
    by_id = {bead["id"]: bead for bead in rows or []}
    root_row = by_id.get(root) or data["root_row"] or {}
    ready: set[str] = data["ready"] or set()
    # #609: every bd problem is a line with its fix; the rest of the report still prints.
    alerts = {
        "missing": f"phase {phase} has no root bead {root}: pour it, or restore it if it was removed",
        "unlabeled": f"root bead {root} lacks phase-{phase}: run bd update {root} --add-label phase-{phase}",
        "undetermined": f"root bead {root} not checked in time: it is missing or lacks phase-{phase}; "
        f"check with bd show {root}",
    }
    header = [alerts[data["root"]]] if data["root"] in alerts else []
    if root_row.get("status") == "closed":
        # Owner, rule 13: closed phases show the same information, e.g. to check one was not closed prematurely.
        header += [
            f"phase {phase} is closed (closed {root_row.get('closed_at')})",
            f"title: {root_row.get('title')}",
            f"close reason: {root_row.get('close_reason')}",
        ]
    notes = [f"STALE: bead rows as of {data['read_at']} (bd list failed)"] if data["stale"] else []
    if data["ready_source"] == "computed" and data["ready"] is not None:
        notes.append("ready: computed (bd ready timed out or failed)")
    notes += [f"bd read failed: {failure.error}; {failure.fix}" for failure in data["failures"]]
    integration_branch = integration_branch or _meta(root_row).get("integration_branch")
    # #609, owner: "the 'atm-bd queues' is required to always return an actionable result": an atm failure is the
    # atm line with its fix and no task rows, never a raise.
    tasks = atm_future.result()
    if tasks.failure:
        atm_note, task_by_id = f"atm read failed: {tasks.failure.error}; {tasks.failure.fix}", {}
    else:
        task_by_id = {task["task_id"]: task for task in tasks.data["tasks"]}
        atm_note = f"atm: {len(task_by_id)} tasks · cron {tasks.data['cron']}"

    def deps(bead: dict[str, Any], kind: str | None = None) -> list[str]:
        return [
            dep["depends_on_id"]
            for dep in bead.get("dependencies") or []
            if isinstance(dep, dict)
            and dep.get("issue_id", bead["id"]) == bead["id"]
            and (kind is None or dep.get("type") == kind)
            and isinstance(dep.get("depends_on_id"), str)
        ]

    children: dict[str, list[dict[str, Any]]] = {}
    for bead in by_id.values():
        parent = bead.get("parent")
        if isinstance(parent, str) and parent and bead.get("status") != "closed":
            children.setdefault(parent, []).append(bead)
    scope = set(by_id) - {root}

    queues: dict[str, list[dict[str, Any]]] = {key: [] for key, _, _ in QUEUES}

    def add(key: str, bead: dict[str, Any], when: str | None, detail: str = "") -> None:
        bead_id = _valid_id(bead, "queue row")
        row = {
            "queue": key,
            "id": bead_id,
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
        add(
            key,
            bead,
            when,
            f"task {task.get('state')}, assignee {task.get('assignee')}, {task.get('reminder_count', 0)} reminders",
        )

    for bead_id in sorted(scope):
        bead = by_id[bead_id]
        stage, metadata = _stage(bead), _meta(bead)
        # Rows come from list --all: a closed bead takes no queue except task_bead_closed.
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
            blockers = [dep for dep in deps(bead, "blocks") if by_id.get(dep, {}).get("status") not in (None, "closed")]
            add(
                "not_ready",
                bead,
                since,
                "blocked by " + ",".join(blockers) if blockers else f"status {bead.get('status')}",
            )
            continue
        if open_children:
            add("not_ready", bead, since, "open children " + ",".join(child["id"] for child in open_children[:3]))
        elif stage == PLAN_REVIEW:
            add("needs_plan_review", bead, since)
        elif stage == "stage:dev":
            add("needs_dev", bead, since, f"difficulty {metadata.get('difficulty', '-')}")
        elif stage == "stage:fix":
            add(
                "needs_fix",
                bead,
                since,
                f"{metadata.get('finding_ref', '-')} round {metadata.get('round', '-')} filed by {metadata.get('filed_by', '-')}",
            )
        elif stage == QA:
            add("needs_qa", bead, since)
        elif stage == FINDING:
            key = "minor_backlog" if str(metadata.get("severity", "")).lower() == "minor" else "needs_finding_fix"
            add(key, bead, since, f"{metadata.get('severity', '-')} by {metadata.get('reviewer', '-')}")
        else:
            add("ready_other", bead, since)

    stack_note, hub = "no integration_branch: stack not checked", stack_future.result()
    stack_failed = False
    if hub is not None:
        stack_note = _git_stack(hub[0], hub[1], queues, now)
        stack_failed = bool(hub[1].failure) or bool(hub[2] and hub[2].startswith("github read failed"))
        hub = hub[2]
    # Owner: a host line on every run, each alert under it.
    hosted = host_future.result()
    host_lines = [host.render(hosted.data)]
    if hosted.failure:
        host_lines.append(f"host read failed: {hosted.failure.error}; {hosted.failure.fix}")
    # Owner, phase m: partial on any collector failure, STALE rows, computed readiness, or a root that is not ok.
    partial = (
        bool(data["failures"])
        or data["stale"]
        or data["ready_source"] == "computed"
        or data["root"] != "ok"
        or bool(tasks.failure)
        or bool(hosted.failure)
        or stack_failed
    )
    status = FAILED if rows is None and tasks.failure else PARTIAL if partial else COMPLETE
    for queue_rows in queues.values():
        queue_rows.sort(key=lambda row: (row["priority"] if row["priority"] is not None else 9, row["id"]))
    return {
        "schema": SCHEMA,
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "root": root,
        "integration_branch": integration_branch,
        "stack": stack_note,
        "atm": atm_note,
        "host": host_lines,
        "github": hub,
        "queues": queues,
        "header": header,
        "notes": notes,
        "rows_unknown": rows is None,
        "exit": status,
    }


def _stack(source, root: str, integration_branch: str | None, repo: Path, with_github: bool, runner):
    """(trunk, git result, github line or None) for the phase's integration branch; None without one.

    source is the cache file's {rows} (no wait) or bd's future (waits for bd's rows)."""
    data = source if isinstance(source, dict) else source.result().data
    data = {"root_row": None, **data}
    by_id = {bead["id"]: bead for bead in data["rows"] or []}
    root_row = by_id.get(root) or data["root_row"] or {}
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
    hub = github.collect(str(trunk), [layer["branch"] for layer in found.data["layers"]], repo, runner=runner)
    if hub.failure:
        return str(trunk), found, f"github read failed: {hub.failure.error}; {hub.failure.fix}"
    return str(trunk), found, github.render(hub.data)


def _git_stack(trunk: str, result, queues: dict[str, list[dict[str, Any]]], now: datetime) -> str:
    """The stack line and one stack_incoherent row per issue, from the git collector against origin/develop."""
    if result.failure:
        # #609: always an actionable result: the failure and its fix, no row, no raise.
        return f"git read failed: {result.failure.error}; {result.failure.fix}"
    data = result.data
    for i, issue in enumerate(data["issues"], 1):
        queues["stack_incoherent"].append(
            {
                "queue": "stack_incoherent",
                "id": f"stack:{trunk}:{i}",
                "stage": "stack",
                "status": "open",
                "assignee": "-",
                "priority": None,
                "since": None,
                "age": age(None, now),
                "title": f"stack on {trunk}",
                "detail": issue,
            }
        )
    # The git collector's summary format the owner saw in the demo; render() adds the "stack: " prefix.
    return git.render(data).splitlines()[0].removeprefix("stack: ")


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
    for key, rows in report["queues"].items():
        if key in QUIET:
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
    state_file.write_text(
        json.dumps({"schema": SCHEMA, "reported": sorted(present)}, indent=1) + "\n", encoding="utf-8"
    )
    if not new_rows:
        return None
    labels = {key: (label, actor) for key, label, actor in QUEUES}
    for row in new_rows:
        row["label"], row["next_actor"] = labels[row["queue"]]
    return {key: report[key] for key in ("schema", "generated_at", "root", "integration_branch", "stack")} | {
        "rows": new_rows
    }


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
        lines.extend((f"\n== {label} ({len(queues[key])})",))
        for row in queues[key]:
            lines.append(
                f"  {_short(row['id'], 44):44} {_short(str(row['assignee']), 10):10} {row['age']:>6}  {_short(str(row['detail'] or row['title']), 70)}"
            )
    if queues["not_ready"] and not show_all:
        counts = Counter(row["kind"] for row in queues["not_ready"])
        summary = " | ".join(
            f"{counts[kind]} {kind}" for kind in ("sprint", "dev", "fix", "qa", "review", "other") if counts[kind]
        )
        lines.append(f"\nbd not-ready: {summary}")
    return "\n".join(lines)


def main(args, *, repo_root: Path, runner=command.run_result, now: datetime | None = None) -> int:
    try:
        report = build(args, repo_root, now=now, runner=runner)
        if not args.json:
            print(render(report, args.all))
            return report["exit"]
        state_file = (
            Path(args.state_file)
            if args.state_file
            else repo_root / ".atm-bd" / "bead-queues" / f"{report['root']}.json"
        )
        result = cron(report, state_file, args.min_age, now=now)
        if result:
            print(json.dumps(result, indent=1))
        return report["exit"]
    except (QueueFailure, OSError, RuntimeError) as error:
        print(f"atm-bd queues: {error}", file=sys.stderr)
        return FAILED
