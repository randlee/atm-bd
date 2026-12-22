"""Read-only phase queue report, backed by bounded bead and ATM reads."""
from __future__ import annotations

import json
import sys
import tomllib
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from ..collectors import atm, git
from .. import command
from . import atm_bd, config
from .log import error_message
from ..command import CommandFailed, Err, Timeout

SCHEMA = "atm-bd-orchestration/bead-queues/v1"
FAILED = 2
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
STALL_REMINDERS = 3
NOT_READY_KINDS = {
    "sprint": "sprint", "group": "sprint", "dev": "dev", "fix": "fix", "finding": "fix",
    "qa": "qa", "plan-review": "review", "review": "review",
}


class QueueFailure(Exception):
    """A failed or malformed source read; no partial report should be shown."""


def _command_error(result: Err) -> str:
    error = result.error
    if isinstance(error, CommandFailed):
        detail = (error.stderr.splitlines()[-1] if error.stderr.splitlines() else f"exit {error.code}")
        return f"{' '.join(error.argv)}: {detail}: {error.fix}"
    if isinstance(error, Timeout):
        return f"{' '.join(error.argv)}: timed out after {error.seconds}s: {error.fix}"
    return f"{error.kind}: {error}: inspect the command output and repair the source"


def run_json(argv: list[str], *, cwd: str | Path, runner=command.run_result, env: dict[str, str] | None = None) -> Any:
    """Run one read command with a 20-second bound and decode its JSON response. The repository decides the
    child environment (`command.repo_env`), never the caller's shell."""
    result = runner(argv, f"repair the source and retry `{' '.join(argv)}`", cwd=cwd, env=env or command.repo_env())
    if isinstance(result, Err):
        raise QueueFailure(_command_error(result))
    try:
        return json.loads(result.value.stdout or "[]")
    except (AttributeError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise QueueFailure(f"{' '.join(argv)}: invalid JSON ({error}): repair the command's JSON output") from error


def _array(value: Any, command_name: str) -> list[dict[str, Any]]:
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise QueueFailure(f"{command_name}: expected a JSON array of objects: repair its JSON output")
    return value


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


def _meta(bead: dict[str, Any]) -> dict[str, Any]:
    metadata = bead.get("metadata")
    return metadata if isinstance(metadata, dict) else {}


def _not_ready_kind(bead: dict[str, Any]) -> str:
    metadata = _meta(bead)
    for value in (_stage(bead).removeprefix("stage:"), metadata.get("template_kind"), metadata.get("kind"), metadata.get("role")):
        if isinstance(value, str) and value in NOT_READY_KINDS:
            return NOT_READY_KINDS[value]
    return "other"


def _resolve(args, repo_root: Path) -> tuple[str, str | None, Path, str | None]:
    if args.phase:
        result = atm_bd.phase_file(str(repo_root), args.phase)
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


def build(args, repo_root: Path, *, now: datetime | None = None, runner=command.run_result) -> dict[str, Any]:
    """Read open, ready, task and relevant closed rows once each and classify the phase."""
    now = now or datetime.now(UTC)
    root, integration_branch, code_root, _ = _resolve(args, repo_root)
    phase = root.rsplit("-phase-", 1)[-1]
    # The phase decides the ATM team and identity, as in the console; the caller's ATM_TEAM and ATM_IDENTITY never do.
    caller = config.phase_caller(repo_root, phase)
    if isinstance(caller, Err):
        raise QueueFailure(f"atm-bd queues: {error_message(asdict(caller.error))}")
    team, lead = caller.value.team, caller.value.lead
    label = f"phase-{phase}"
    scoped = ["-l", label, "--exclude-label", "anchor", "-n", "0", "--json"]
    beads = _array(run_json(["bd", "--readonly", "list", *scoped], cwd=repo_root, runner=runner), "bd list")
    by_id = {_valid_id(bead, "bd list"): bead for bead in beads}
    if root not in by_id:
        raise QueueFailure(f"bd list: root bead {root} is closed, missing, or lacks {label}: restore the open phase root")

    def deps(bead: dict[str, Any], kind: str | None = None) -> list[str]:
        return [dep["depends_on_id"] for dep in bead.get("dependencies") or []
                if isinstance(dep, dict) and dep.get("issue_id", bead["id"]) == bead["id"]
                and (kind is None or dep.get("type") == kind) and isinstance(dep.get("depends_on_id"), str)]

    external_ids = sorted({dep for bead in beads if _stage(bead) == "stage:sprint"
                           for dep in deps(bead, "blocks") if dep not in by_id})
    external: dict[str, dict[str, Any]] = {}
    if external_ids:
        rows = _array(run_json(["bd", "list", "--status", "open,in_progress,blocked,deferred,closed", "-n", "0",
                                "--id", ",".join(external_ids), "--json"], cwd=repo_root, runner=runner), "bd list blockers")
        external = {_valid_id(bead, "bd list blockers"): bead for bead in rows}
    integration_branch = integration_branch or _meta(by_id[root]).get("integration_branch")
    ready_rows = _array(run_json(["bd", "ready", *scoped], cwd=repo_root, runner=runner), "bd ready")
    ready = {_valid_id(bead, "bd ready") for bead in ready_rows}
    # #609, owner: "the 'atm-bd queues' is required to always return an actionable result": an atm failure is the
    # atm line with its fix and no task rows, never a raise.
    tasks = atm.collect(phase, team, lead, repo_root, runner=runner)
    if tasks.failure:
        atm_note, task_by_id = f"atm read failed: {tasks.failure.error}; {tasks.failure.fix}", {}
    else:
        task_by_id = {task["task_id"]: task for task in tasks.data["tasks"]}
        atm_note = f"atm: {len(task_by_id)} tasks · cron {tasks.data['cron']}"
    unknown = sorted(set(task_by_id) - set(by_id))
    closed: dict[str, dict[str, Any]] = {}
    if unknown:
        closed_rows = _array(run_json(["bd", "list", "--status", "closed", "-n", "0", "--id", ",".join(unknown), "--json"], cwd=repo_root, runner=runner), "bd list --status closed")
        closed = {_valid_id(bead, "bd list --status closed"): bead for bead in closed_rows}

    children: dict[str, list[dict[str, Any]]] = {}
    sprint_findings: dict[str, list[str]] = {}
    for bead in beads:
        parent = bead.get("parent")
        if isinstance(parent, str) and parent:
            children.setdefault(parent, []).append(bead)
        sprint = _meta(bead).get("sprint_bead")
        if _stage(bead) == FINDING and isinstance(sprint, str) and bead.get("status") != "closed":
            sprint_findings.setdefault(sprint, []).append(bead["id"])
    scope = set(by_id) - {root}

    queues: dict[str, list[dict[str, Any]]] = {key: [] for key, _, _ in QUEUES}

    def add(key: str, bead: dict[str, Any], when: str | None, detail: str = "") -> None:
        bead_id = _valid_id(bead, "queue row")
        row = {"queue": key, "id": bead_id, "stage": _stage(bead).removeprefix("stage:"),
               "status": bead.get("status", "unknown"), "assignee": bead.get("assignee") or "-",
               "priority": bead.get("priority"), "since": when, "age": age(when, now),
               "title": bead.get("title", ""), "detail": detail}
        if key == "not_ready":
            row["kind"] = _not_ready_kind(bead)
        queues[key].append(row)

    for task_id, task in task_by_id.items():
        bead = by_id.get(task_id) if task_id in scope else closed.get(task_id)
        if bead is None or _stage(bead) == "stage:stack":
            continue
        key = "task_bead_closed" if bead.get("status") == "closed" else "in_flight"
        if key == "in_flight" and task.get("state") == "active" and (task.get("reminder_count") or 0) >= STALL_REMINDERS:
            key = "task_stalled"
        when = bead.get("closed_at") if key == "task_bead_closed" else task.get("assigned_at")
        add(key, bead, when, f"task {task.get('state')}, assignee {task.get('assignee')}, {task.get('reminder_count', 0)} reminders")

    for bead_id in sorted(scope):
        bead = by_id[bead_id]
        stage, metadata = _stage(bead), _meta(bead)
        if stage == "stage:stack" or bead_id in task_by_id:
            continue
        open_children = children.get(bead_id, [])
        since = bead.get("updated_at") or bead.get("created_at")
        if stage == "stage:sprint":
            blocker_rows = {**external, **by_id}
            blockers = sorted({ident for ident in deps(bead, "blocks") + sprint_findings.get(bead_id, [])
                               if blocker_rows.get(ident, {}).get("status") != "closed"})
            if blockers:
                detail = ", ".join(f"{ident} ({blocker_rows.get(ident, {}).get('status') or 'unknown'})" for ident in blockers)
                add("not_ready", bead, since, f"blocked by {detail}")
                continue
            if not open_children:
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

    # The owner: "start w/ git query of branches 'based' on specified integration branch": git runs on every queues run.
    # --stack stays accepted; it will select the github collector in a later layer.
    stack_note = "no integration_branch: stack not checked"
    if integration_branch:
        end_rows = (bead for bid, bead in by_id.items() if bid.startswith(f"{root}.end-"))
        start = _meta(by_id[root]).get("base") or next(
            (_meta(bead)["base_commit"] for bead in end_rows if _meta(bead).get("base_commit")), None)
        stack_note = _git_stack(str(integration_branch), start, code_root, queues, now, runner)
    for rows in queues.values():
        rows.sort(key=lambda row: (row["priority"] if row["priority"] is not None else 9, row["id"]))
    return {"schema": SCHEMA, "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "root": root,
            "integration_branch": integration_branch, "stack": stack_note, "atm": atm_note, "queues": queues}


def _git_stack(trunk: str, start: str | None, repo: Path, queues: dict[str, list[dict[str, Any]]], now: datetime,
               runner=command.run_result) -> str:
    """The stack line and one stack_incoherent row per issue, from the git collector against origin/develop."""
    result = git.collect(trunk, "origin/develop", repo, runner=runner, start=start)
    if result.failure:
        # #609: always an actionable result: the failure and its fix, no row, no raise.
        return f"git read failed: {result.failure.error}; {result.failure.fix}"
    data = result.data
    for i, issue in enumerate(data["issues"], 1):
        queues["stack_incoherent"].append({"queue": "stack_incoherent", "id": f"stack:{trunk}:{i}", "stage": "stack",
                                           "status": "open", "assignee": "-", "priority": None, "since": None,
                                           "age": age(None, now), "title": f"stack on {trunk}", "detail": issue})
    # The git collector's summary format the owner saw in the demo; render() adds the "stack: " prefix.
    return git.render(data).splitlines()[0].removeprefix("stack: ")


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
    if not new_rows:
        return None
    labels = {key: (label, actor) for key, label, actor in QUEUES}
    for row in new_rows:
        row["label"], row["next_actor"] = labels[row["queue"]]
    return {key: report[key] for key in ("schema", "generated_at", "root", "integration_branch", "stack")} | {"rows": new_rows}


def _short(text: str, size: int) -> str:
    return text if len(text) <= size else text[:size - 1] + "…"


def render(report: dict[str, Any], show_all: bool) -> str:
    queues = report["queues"]
    lines = [f"Bead queues · descendants of {report['root']} · {report['generated_at']}", f"stack: {report['stack']}",
             report["atm"], "",
             f"  {'queue':42} {'count':>5}  next actor"]
    for key, label, actor in QUEUES:
        lines.append(f"  {label:42} {len(queues[key]):>5}  {actor}")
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


def main(args, *, repo_root: Path, runner=command.run_result, now: datetime | None = None) -> int:
    try:
        report = build(args, repo_root, now=now, runner=runner)
        if not args.json:
            print(render(report, args.all))
            return 0
        state_file = Path(args.state_file) if args.state_file else repo_root / ".atm-bd" / "bead-queues" / f"{report['root']}.json"
        result = cron(report, state_file, args.min_age, now=now)
        if result:
            print(json.dumps(result, indent=1))
        return 0
    except (QueueFailure, OSError, RuntimeError) as error:
        print(f"atm-bd queues: {error}", file=sys.stderr)
        return FAILED
