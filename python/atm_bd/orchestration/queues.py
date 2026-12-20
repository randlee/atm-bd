"""Read-only phase queue report: independent bd, ATM, stack and host collectors run in parallel."""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import tomllib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from . import atm_bd, command, config
from .log import error_message
from .result import CommandFailed, Err, Timeout

SCHEMA = "atm-bd-orchestration/bead-queues/v1"
FAILED, PARTIAL = 2, 3
# Per-call bounds: bd keeps the runner's 20s (a dolt read on a busy host can take seconds); atm reads local files, so 10s.
BD_TIMEOUT_S, ATM_TIMEOUT_S = command.DEFAULT_TIMEOUT_S, 10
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
TASK_QUEUES = {"in_flight", "task_stalled"}  # countable from ATM tasks alone
ATM_QUEUES = TASK_QUEUES | {"task_bead_closed"}
STALL_REMINDERS = 3
NOT_READY_KINDS = {
    "sprint": "sprint", "group": "sprint", "dev": "dev", "fix": "fix", "finding": "fix",
    "qa": "qa", "plan-review": "review", "review": "review",
}


class QueueFailure(Exception):
    """A failed or malformed source read; `fix` is the remedy. It stops only the collector that raised it."""

    def __init__(self, error: str, fix: str = "repair the command's JSON output and retry") -> None:
        super().__init__(error)
        self.fix = fix


def _command_error(result: Err) -> QueueFailure:
    error = result.error
    if isinstance(error, CommandFailed):
        lines = error.stderr.splitlines()
        return QueueFailure(f"{' '.join(error.argv)}: {lines[-1] if lines else f'exit {error.code}'}", error.fix)
    if isinstance(error, Timeout):
        return QueueFailure(f"{' '.join(error.argv)}: timed out after {error.seconds}s", error.fix)
    return QueueFailure(f"{error.kind}: {error}", "inspect the command output and repair the source")


def run_json(argv: list[str], *, cwd: str | Path, runner=command.run, env: dict[str, str] | None = None,
             timeout_s: int = command.DEFAULT_TIMEOUT_S) -> Any:
    """Run one bounded read command and decode its JSON response. The repository decides the child environment
    (`command.repo_env`), never the caller's shell."""
    result = runner(argv, f"repair the source and retry `{' '.join(argv)}`", cwd=cwd, env=env or command.repo_env(),
                    timeout_s=timeout_s)
    if isinstance(result, Err):
        raise _command_error(result)
    try:
        return json.loads(result.value.stdout or "[]")
    except (AttributeError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise QueueFailure(f"{' '.join(argv)}: invalid JSON ({error})") from error


def _array(value: Any, command_name: str) -> list[dict[str, Any]]:
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise QueueFailure(f"{command_name}: expected a JSON array of objects")
    return value


def _collect(source: str, read) -> tuple[Any, dict[str, str] | None]:
    """One collector's (data, None) or (None, {source, error, fix}); nothing raises out of the pool."""
    try:
        return read(), None
    except (QueueFailure, OSError) as failure:
        return None, {"source": source, "error": str(failure), "fix": getattr(failure, "fix", "repair the source and retry")}


def _ignored_dir(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    if folder.name == "bead-queues" and not (folder / ".gitignore").exists():
        (folder / ".gitignore").write_text("*\n", encoding="utf-8")
    return folder


def _write_cache(path: Path, data: dict[str, Any]) -> None:
    """Replace the whole cache file: a temp file in the same folder, then os.replace; never an edit in place."""
    with tempfile.NamedTemporaryFile("w", dir=_ignored_dir(path.parent), prefix=path.name, suffix=".tmp",
                                     delete=False, encoding="utf-8") as handle:
        json.dump(data, handle)
    os.replace(handle.name, path)


def _read_cache(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("beads"), list) else None


def host_line(paths: list[tuple[str, Path]]) -> str:
    """Load as a share of cores and free disk per distinct device among `paths` (label, path)."""
    cores = os.cpu_count() or 1
    try:
        load = os.getloadavg()[0]
        parts = [f"load {load:.1f} on {cores} cores ({load / cores:.0%})"]
    except (AttributeError, OSError):
        parts = ["load n/a"]
    devices = set()
    for label, path in paths:
        try:
            device = os.stat(path).st_dev
        except OSError:
            continue
        if device not in devices:
            devices.add(device)
            usage = shutil.disk_usage(path)
            parts.append(f"disk{label} {usage.free / 1e9:.1f} GB free of {usage.total / 1e9:.0f} GB ({usage.free / usage.total:.0%})")
    return "host: " + " · ".join(parts)


def _dolt_dir(repo_root: Path) -> Path:
    """Where bd's dolt data lives: the shared server's folder when one exists, else the repository's .beads."""
    shared = Path.home() / ".beads" / "shared-server"
    return shared if shared.exists() else repo_root / ".beads"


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
        raise QueueFailure(f"{command_name}: every bead row must have a nonempty id")
    return value


def _deps(bead: dict[str, Any], kind: str | None = None) -> list[str]:
    return [dep["depends_on_id"] for dep in bead.get("dependencies") or []
            if isinstance(dep, dict) and dep.get("issue_id", bead["id"]) == bead["id"]
            and (kind is None or dep.get("type") == kind) and isinstance(dep.get("depends_on_id"), str)]


def _bd_rows(root: str, label: str, repo_root: Path, runner) -> dict[str, Any]:
    """The bd collector: exactly two phase-scoped reads in parallel, every status of the phase's rows and its ready ids."""
    scoped = ["-l", label, "--exclude-label", "anchor", "-n", "0", "--json"]

    def read(argv: list[str], name: str) -> list[dict[str, Any]]:
        return _array(run_json(argv, cwd=repo_root, runner=runner, timeout_s=BD_TIMEOUT_S), name)

    with ThreadPoolExecutor(2) as pool:
        listed = pool.submit(read, ["bd", "--readonly", "list", "--all", *scoped], "bd list")
        ready_rows = pool.submit(read, ["bd", "--readonly", "ready", *scoped], "bd ready")
        beads = listed.result()
        if root not in {_valid_id(bead, "bd list") for bead in beads}:
            raise QueueFailure(f"bd list: root bead {root} is missing or lacks {label}", "restore the phase root")
        ready = sorted(_valid_id(bead, "bd ready") for bead in ready_rows.result())
    return {"beads": beads, "ready": ready}


def _atm_tasks(team: str, lead: str, repo_root: Path, runner) -> dict[str, dict[str, Any]]:
    tasks = _array(run_json(["atm", "task", "list", "--all", "--json", "--team", team, "--as", lead], cwd=repo_root,
                            runner=runner, timeout_s=ATM_TIMEOUT_S, env=command.repo_env(ATM_IDENTITY=lead, ATM_TEAM=team)),
                   "atm task list")
    if any(not isinstance(task.get("task_id"), str) or not task["task_id"] for task in tasks):
        raise QueueFailure("atm task list --all --json: every task row must have task_id")
    return {task["task_id"]: task for task in tasks}


def _stack_layers(beads: list[dict[str, Any]]) -> tuple[str, ...]:
    metas = [_meta(bead) for bead in beads]
    layered = sorted((meta["layer"], meta["branch"]) for meta in metas
                     if isinstance(meta.get("layer"), int) and not isinstance(meta["layer"], bool)
                     and isinstance(meta.get("branch"), str) and meta["branch"])
    return tuple(dict.fromkeys(branch for _, branch in layered))


def build(args, repo_root: Path, *, now: datetime | None = None, runner=command.run, host=None) -> dict[str, Any]:
    """Run the bd, ATM, stack and host collectors in parallel and classify the phase from whatever they returned."""
    now = now or datetime.now(UTC)
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    root, integration_branch, code_root, _ = _resolve(args, repo_root)
    phase = root.rsplit("-phase-", 1)[-1]
    # The phase decides the ATM team and identity, as in the console; the caller's ATM_TEAM and ATM_IDENTITY never do.
    caller = config.phase_caller(repo_root, phase)
    if isinstance(caller, Err):
        raise QueueFailure(f"atm-bd queues: {error_message(asdict(caller.error))}")
    team, lead = caller.value.team, caller.value.lead
    cache_path = repo_root / ".atm-bd" / "bead-queues" / f"{root}.beads.json"
    cache = _read_cache(cache_path)
    host = host or (lambda: host_line([("", repo_root), (" dolt", _dolt_dir(repo_root))]))

    def stack_collect(bd_future) -> tuple[str, list[dict[str, Any]]]:
        if not args.stack:
            return "not checked (--stack reads it)", []
        data = bd_future.result()[0] or cache
        if data is None:
            raise QueueFailure("no bead rows, live or cached, name the stack layers", "restore bd, then rerun with --stack")
        root_row = next((bead for bead in data["beads"] if bead.get("id") == root), {})
        branch = integration_branch or _meta(root_row).get("integration_branch")
        if not branch:
            return "no integration_branch: stack not checked", []
        return stacks(str(branch), now, code_root, runner, _stack_layers(data["beads"]))

    with ThreadPoolExecutor(4) as pool:
        bd_future = pool.submit(_collect, "bd", lambda: _bd_rows(root, f"phase-{phase}", repo_root, runner))
        atm_future = pool.submit(_collect, "atm", lambda: _atm_tasks(team, lead, repo_root, runner))
        stack_future = pool.submit(_collect, "stack", lambda: stack_collect(bd_future))
        host_future = pool.submit(_collect, "host", host)
    (bd_data, bd_failure), (tasks, atm_failure) = bd_future.result(), atm_future.result()
    (stack_result, stack_failure), (host_text, host_failure) = stack_future.result(), host_future.result()
    unavailable = [failure for failure in (bd_failure, atm_failure, stack_failure, host_failure) if failure]
    unknown = {"stack_incoherent"} if stack_failure else set()
    stale = None
    if bd_data is not None:
        try:
            _write_cache(cache_path, {"schema": SCHEMA, "root": root, "read_at": stamp, **bd_data})
        except OSError as error:
            unavailable.append({"source": "cache", "error": str(error), "fix": f"make {cache_path.parent} writable"})
    else:
        # A bd failure or timeout falls back to the last cached rows, with live ATM tasks overlaid. For future dev agents:
        # in practice bd timeouts come from CPU load on the host, which is why the host line sits next to this alert; the
        # report text itself does not claim a cause.
        bd_data, stale = cache, (cache or {}).get("read_at", "unknown")
        if cache is None:
            unknown |= {key for key, _, _ in QUEUES} - TASK_QUEUES
    if tasks is None:
        tasks, unknown = {}, unknown | ATM_QUEUES
    beads = bd_data["beads"] if bd_data else []
    ready = set((bd_data or {}).get("ready", []))
    by_id = {_valid_id(bead, "bd list"): bead for bead in beads}

    children: dict[str, list[dict[str, Any]]] = {}
    sprint_findings: dict[str, list[str]] = {}
    for bead in beads:
        parent = bead.get("parent")
        if isinstance(parent, str) and parent and bead.get("status") != "closed":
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

    for task_id, task in tasks.items():
        bead = by_id.get(task_id) if task_id in scope else None  # a task whose bead is outside the phase is not counted
        if bead is None and bd_data is None and task_id.startswith(f"{root}."):
            bead = {"id": task_id, "title": task.get("title", ""), "status": "unknown"}  # no bead state: the task alone
        if bead is None or _stage(bead) == "stage:stack":
            continue
        # From the cache, an open task means in flight whatever state the cached row had.
        key = "task_bead_closed" if bead.get("status") == "closed" and not stale else "in_flight"
        if key == "in_flight" and task.get("state") == "active" and (task.get("reminder_count") or 0) >= STALL_REMINDERS:
            key = "task_stalled"
        when = bead.get("closed_at") if key == "task_bead_closed" else task.get("assigned_at")
        add(key, bead, when, f"task {task.get('state')}, assignee {task.get('assignee')}, {task.get('reminder_count', 0)} reminders")

    for bead_id in sorted(scope):
        bead = by_id[bead_id]
        stage, metadata = _stage(bead), _meta(bead)
        if stage == "stage:stack" or bead_id in tasks or bead.get("status") == "closed":
            continue
        open_children = children.get(bead_id, [])
        since = bead.get("updated_at") or bead.get("created_at")
        if stage == "stage:sprint":
            # A blocker outside the phase has no row here; bd ready alone says whether it still blocks.
            blockers = sorted({ident for ident in _deps(bead, "blocks") + sprint_findings.get(bead_id, [])
                               if by_id.get(ident, {}).get("status", "outside phase") != "closed"
                               and (ident in by_id or bead_id not in ready)})
            if blockers:
                detail = ", ".join(f"{ident} ({by_id.get(ident, {}).get('status') or 'outside phase'})" for ident in blockers)
                add("not_ready", bead, since, f"blocked by {detail}")
                continue
            if not open_children:
                add("container_closable", bead, since, "no open children")
                continue
        if bead.get("status") == "in_progress":
            add("claimed_no_task", bead, bead.get("started_at") or bead.get("updated_at"))
            continue
        if bead.get("status") != "open" or bead_id not in ready:
            blockers = [dep for dep in _deps(bead, "blocks") if dep in by_id]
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

    stack_note, stack_rows = stack_result or (f"unavailable: {stack_failure and stack_failure['error']}", [])
    queues["stack_incoherent"] += stack_rows
    for rows in queues.values():
        rows.sort(key=lambda row: (row["priority"] if row["priority"] is not None else 9, row["id"]))
    return {"schema": SCHEMA, "generated_at": stamp, "root": root,
            "integration_branch": integration_branch or _meta(by_id.get(root, {})).get("integration_branch"),
            "stack": stack_note, "host": host_text or "host: n/a", "stale_as_of": stale, "unavailable": unavailable,
            "unknown_queues": sorted(unknown), "queues": queues}


def _worktrees(repo_root: Path, runner=command.run) -> dict[str, str]:
    result = runner(["git", "worktree", "list", "--porcelain"], "inspect the phase code checkout", cwd=repo_root)
    if isinstance(result, Err):
        raise _command_error(result)
    found: dict[str, str] = {}
    path: str | None = None
    for line in result.value.stdout.splitlines():
        if line.startswith("worktree "):
            path = line[9:]
        elif line.startswith("branch refs/heads/") and path:
            found[line[18:]] = path
    return found


def _stack_view(trunk: str, candidates: list[str], paths: dict[str, str], runner=command.run) -> tuple[dict[str, Any] | None, list[str]]:
    """The one `gh stack view --json` of the phase stack, read from the trunk worktree or, failing that, a layer worktree.
    Returns (view, reasons). The view is None when no worktree can produce it (gh missing, no API, not a stack); the reasons then
    carry every attempt's verbatim error so the caller can announce the fallback to local git."""
    reasons: list[str] = []
    for branch in list(dict.fromkeys([trunk, *candidates]))[:5]:
        worktree = paths.get(branch)
        if worktree is None:
            continue
        result = runner(["gh", "stack", "view", "--json"], "run `gh stack view --json` in a worktree of the phase stack", cwd=worktree)
        if isinstance(result, Err):
            reasons.append(f"{branch} ({worktree}): {error_message(asdict(result.error))}")
            continue
        try:
            view = json.loads(result.value.stdout)
        except ValueError as error:
            reasons.append(f"{branch} ({worktree}): `gh stack view --json` output is not JSON: {error}")
            continue
        if isinstance(view, dict) and view.get("trunk") == trunk and isinstance(view.get("branches"), list):
            return view, reasons
        got = view.get("trunk") if isinstance(view, dict) else type(view).__name__
        reasons.append(f"{branch} ({worktree}): `gh stack view --json` is for trunk {got!r} (expected {trunk!r}) "
                       f"or has no `branches` list")
    if not reasons:
        reasons.append(f"no worktree of {trunk} or its layers to run `gh stack view --json` in")
    return None, reasons


def _sha(value: Any) -> str:
    return str(value)[:9] if value else "unknown"


def _view_issues(view: dict[str, Any], trunk: str, paths: dict[str, str]) -> list[str]:
    """Every stack fault in one view: a layer needing rebase, or an unmerged layer with no PR. Reports only; never changes the stack."""
    issues, lower, lower_head = [], trunk, None
    for branch in view["branches"]:
        name = branch.get("name")
        if name == trunk:
            lower, lower_head = trunk, branch.get("head")
            continue
        if not branch.get("isMerged"):
            where = paths.get(name) or paths.get(trunk) or "<stack worktree>"
            pr = branch.get("pr") or {}
            label = f"{name} (PR #{pr['number']})" if pr.get("number") else name
            if branch.get("needsRebase"):
                issues.append(f"{label} needs rebase: its base {_sha(branch.get('base'))} is not the head {_sha(lower_head)} of {lower}; "
                              f"the stack writer runs `gh stack rebase` in {where}")
            if not pr:
                issues.append(f"{name} has no PR; the stack writer runs `gh stack submit` in {where}")
        lower, lower_head = name, branch.get("head")
    return issues


def _local_issues(trunk: str, layers: list[str], paths: dict[str, str], repo_root: Path, runner=command.run) -> list[str]:
    """Read-only fallback when gh cannot give the stack: each layer must contain the head of the layer below."""
    issues, lower = [], trunk
    for name in layers:
        if name not in paths or lower not in (paths.keys() | {trunk}):
            continue
        fix = f"inspect `git merge-base --is-ancestor {lower} {name}`"
        result = runner(["git", "merge-base", "--is-ancestor", lower, name], fix, cwd=repo_root, ok_codes=(0, 1))
        if isinstance(result, Err):
            raise _command_error(result)
        if result.value.code == 1:
            issues.append(f"{name} does not contain the head of {lower} (`git merge-base --is-ancestor {lower} {name}` exited 1); "
                          f"the stack writer rebases it onto {lower} in {paths[name]}")
        lower = name
    return issues


def _stack_row(row_id: str, title: str, detail: str, now: datetime) -> dict[str, Any]:
    return {"queue": "stack_incoherent", "id": row_id, "stage": "stack", "status": "open", "assignee": "-",
            "priority": None, "since": None, "age": age(None, now), "title": title, "detail": detail}


def stacks(trunk: str, now: datetime, repo_root: Path, runner=command.run,
           layers: tuple[str, ...] = ()) -> tuple[str, list[dict[str, Any]]]:
    """One stack check: one `gh stack view --json`, or the local read-only fallback; returns (note, queue rows)."""
    rows = []
    paths = _worktrees(repo_root, runner)
    view, reasons = _stack_view(trunk, list(reversed(layers)), paths, runner)
    if view is not None:
        issues, source = _view_issues(view, trunk, paths), "gh stack view"
    else:
        issues, source = _local_issues(trunk, list(layers), paths, repo_root, runner), "local git"
        degraded = ("gh stack view unavailable, fell back to local git, which cannot see needsRebase or missing-PR faults: "
                    + "; ".join(reasons))
        print(f"atm-bd queues: {degraded}", file=sys.stderr)
        source += ": " + "; ".join(reasons)
        rows.append(_stack_row(f"stack:{trunk}:gh-unavailable", f"stack on {trunk} (degraded)", degraded, now))
    if issues:
        rows.append(_stack_row(f"stack:{trunk}", f"stack on {trunk}", "; ".join(issues), now))
    return f"{len(issues)} stack issue(s) on {trunk} ({source})", rows


def cron(report: dict[str, Any], state_file: Path, min_age: int, *, now: datetime | None = None) -> dict[str, Any] | None:
    try:
        seen = set(json.loads(state_file.read_text(encoding="utf-8")).get("reported", []))
    except FileNotFoundError:
        seen = set()
    except (OSError, ValueError, AttributeError) as error:
        raise QueueFailure(f"{state_file}: {error}", "repair or remove the queue state file") from error
    now = now or datetime.now(UTC)
    unknown = set(report["unknown_queues"])
    # Rows of a queue that was not read keep their reported state, so they do not fire again when it returns.
    present, new_rows = {identity for identity in seen if identity.split(":", 1)[0] in unknown}, []
    for key, rows in report["queues"].items():
        if key in QUIET or key in unknown:
            continue
        for row in rows:
            identity = f"{key}:{row['id']}"
            entered = _timestamp(row["since"])
            if min_age > 0 and entered is not None and now - entered < timedelta(minutes=min_age):
                continue
            present.add(identity)
            if identity not in seen:
                new_rows.append(row)
    _ignored_dir(state_file.parent)
    state_file.write_text(json.dumps({"schema": SCHEMA, "reported": sorted(present)}, indent=1) + "\n", encoding="utf-8")
    if not new_rows and not report["unavailable"]:
        return None
    labels = {key: (label, actor) for key, label, actor in QUEUES}
    for row in new_rows:
        row["label"], row["next_actor"] = labels[row["queue"]]
    return {key: report[key] for key in ("schema", "generated_at", "root", "integration_branch", "stack", "stale_as_of", "unknown_queues", "unavailable")} | {"rows": new_rows}


def _short(text: str, size: int) -> str:
    return text if len(text) <= size else text[:size - 1] + "…"


def render(report: dict[str, Any], show_all: bool) -> str:
    queues = report["queues"]
    unknown, stale = set(report["unknown_queues"]), report["stale_as_of"]
    mark = "" if not stale else f" · STALE: bead states as of {stale}" if stale != "unknown" else " · NO bead states (no cache)"
    lines = [f"Bead queues · descendants of {report['root']} · {report['generated_at']}{mark}", report["host"],
             *(f"ALERT {item['source']} unavailable: {item['error']}: {item['fix']}" for item in report["unavailable"]),
             f"stack: {report['stack']}", "", f"  {'queue':42} {'count':>5}  next actor"]
    for key, label, actor in QUEUES:
        lines.append(f"  {label:42} {'?' if key in unknown else len(queues[key]):>5}  {actor}")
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


def main(args, *, repo_root: Path, runner=command.run, now: datetime | None = None, host=None) -> int:
    """Exit 0 when every collector answered, 3 when some failed but queues were shown, 2 when nothing usable was read."""
    try:
        report = build(args, repo_root, now=now, runner=runner, host=host)
        usable = {key for key, _, _ in QUEUES} - set(report["unknown_queues"]) - {"stack_incoherent"}
        code = 0 if not report["unavailable"] else PARTIAL if usable else FAILED
        if not args.json:
            print(render(report, args.all))
            return code
        state_file = Path(args.state_file) if args.state_file else repo_root / ".atm-bd" / "bead-queues" / f"{report['root']}.json"
        result = cron(report, state_file, args.min_age, now=now)
        if result:
            print(json.dumps(result, indent=1))
        return code
    except (QueueFailure, OSError, RuntimeError) as error:
        print(f"atm-bd queues: {error}", file=sys.stderr)
        return FAILED
