"""Profile-agnostic cached cron planning, closes, and assignment selection."""

from __future__ import annotations

import heapq
import json
import os
import re
import subprocess
import sys
import tomllib
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, cast

from atm_bd_types import Action, Assign, ErrorId, Refusal, Report, Status, TaskFact, TaskState

from atm_bd.beads import CachedBead
from atm_bd.cron_errors import CronFailure, start_failure
from atm_bd.identity import caller_identity

CRON_TIMEOUT_MS = 30000


def journal_tick(phase: str, store: Any, report: Callable[[dict[str, Any]], bool]) -> Refusal | None:
    """Drain a phase journal and acknowledge escalations only after delivery.

    The drain and acknowledgement protocol follows atm-bd-orchestration 9ab8be4
    (atm_bd_core.tick and atm_bd_core.store.cache).
    """
    try:
        escalations = store.drain()
        store.cache.sync(phase, 4)
        failed = False
        for item in escalations:
            if not report(item):
                failed = True
                continue
            store.mark_announced(item["seq"])
        return Refusal(ErrorId.ATM_UNAVAILABLE, reason="journal escalation report failed") if failed else None
    except Exception as error:  # noqa: BLE001 - the tick reports cache failures as typed refusals.
        return Refusal(ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=f"journal drain or sync failed: {error}")


def _report_escalation(repo: Path, phase: str, item: dict[str, Any]) -> bool:
    """Deliver a journal escalation as core's tick executor does before acknowledging it."""
    with (repo / ".atm-bd" / f"phase-{phase}.toml").open("rb") as source:
        config = tomllib.load(source)
    lead, team = config["phase-lead"], config["team"]
    if not isinstance(lead, str) or not lead or not isinstance(team, str) or not team:
        raise ValueError("phase-lead and team are required to report journal escalations")
    reason = item.get("last_error") or "journal write escalated"
    error = "BEAD_RACED" if reason.startswith("BD_CACHE.PRECONDITION:") else "CACHE_UNAVAILABLE"
    message = f"[cache] ({item['bead']}) {error}: {reason}"
    recipient = lead if "@" in lead else f"{lead}@{team}"
    try:
        result = subprocess.run(
            ["atm", "send", recipient, "--stdin"],
            input=message,
            text=True,
            capture_output=True,
            check=False,
            timeout=2.5,
            env=os.environ.copy(),
        )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _phase_context(repo: Path, phase: str):
    from atm_bd.store.phase import PhaseFilesCli

    path = repo / ".atm-bd" / f"phase-{phase}.toml"
    value = PhaseFilesCli().load(str(path), "lite")
    if isinstance(value, Refusal):
        raise CronFailure(value, "Fix the phase file and installed lite profile, then retry.")
    return value


def _stop_check(phase: str, phase_file, store) -> dict[str, Any]:
    root = phase_file.key("root")
    if not root:
        raise CronFailure(
            Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="missing plugin.root"),
            "Set plugin.root in the phase file, then retry.",
        )
    try:
        store.cache.sync(phase, 4)
        reply = store.cache.get(root)
        if reply.get("pending", 0):
            return {"stop": False}
        row = reply["row"]["bead"]
        return {"stop": True, "reason": "phase closed"} if row["status"] == "closed" else {"stop": False}
    except (OSError, RuntimeError, KeyError, TypeError, ValueError) as error:
        raise CronFailure(
            Refusal(ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=str(error)),
            "Check the beads cache and phase configuration, then retry.",
        ) from error


def _tick(phase: str, repo: Path, store, phase_file, decide) -> dict[str, Any]:
    from atm_bd.cron_collect import collect, load_params
    from atm_bd.cron_execute import execute

    try:
        refusal = journal_tick(phase, store, lambda item: _report_escalation(repo, phase, item))
        if refusal is not None and refusal.id != ErrorId.ATM_UNAVAILABLE:
            raise CronFailure(refusal, "Check the beads cache and journal, then retry.")
        facts, ci_error = collect(phase, phase_file, store, repo)
    finally:
        store.cache.close()
    skill = repo / ".claude" / "skills" / "atm-bd-lite"
    params = load_params(skill)
    from atm_bd.atm import read_team_roles

    team = phase_file.key("team")
    lead = phase_file.phase_lead
    roles = read_team_roles(team, phase, repo)
    if isinstance(roles, Refusal):
        raise start_failure(roles)
    if lead not in roles:
        raise start_failure(Refusal(ErrorId.PHASE_LEAD_NOT_ON_TEAM, agent=lead, team=team, phase=phase))
    actions = decide(facts, params)
    if not isinstance(actions, list):
        raise TypeError("cron decide must return a list of actions")
    if ci_error is not None:
        actions.append(
            Report(
                "cron:ci-read",
                "provider",
                None,
                ci_error.message() + " Check provider access and pull request checks, then retry.",
            )
        )
    if not team or not lead:
        raise ValueError("phase team and phase-lead are required")
    outcomes = execute(actions, repo, skill, repo / ".atm-bd" / "state" / f"phase-{phase}", lead, team)
    failures = [start_failure(outcome.refusal).message() for outcome in outcomes if outcome.refusal is not None]
    if refusal is not None:
        failures.append(start_failure(refusal).message())
    output = [
        {"kind": "error", "body": body.encode("utf-8")[:65536].decode("utf-8", errors="ignore")}
        for body in failures[:31]
    ]
    if len(failures) > 31:
        body = "\n".join(failures[31:]).encode("utf-8")[:65536].decode("utf-8", errors="ignore")
        output.append({"kind": "error", "body": body})
    return {"result": "pass-through", **({"cron-output": output} if output else {})}


def _handle_cron(envelope: dict[str, Any], repo: Path | None = None, decide=None) -> dict[str, Any]:
    """Handle ATM cron requests using the selected phase's store and lite decision function."""
    hook, phase = envelope.get("hook"), envelope.get("phase")
    if hook not in ("cron.tick", "cron.stop") or not isinstance(phase, str):
        raise CronFailure(
            Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="unsupported hook or missing phase"),
            "Supply a supported cron hook and phase, then retry.",
        )
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", phase) or phase in {".", ".."}:
        raise CronFailure(
            Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="invalid phase name"), "Use a single phase name, then retry."
        )
    repo = Path.cwd() if repo is None else repo
    try:
        from atm_bd.store.cache import CacheStore
    except ModuleNotFoundError as error:
        if error.name != "bd_cache_rs":
            raise
        missing = Refusal(
            ErrorId.CACHE_UNAVAILABLE,
            phase=phase,
            reason="bd_cache_rs is not on PyPI; install the bd-cache-rs 0.2.0 wheel built from beads-cache, then retry",
        )
        failure = CronFailure(missing, "Install the bd-cache-rs 0.2.0 wheel, then retry.")
        if hook == "cron.stop":
            raise failure
        return {"result": "refused", "message": failure.message()}
    try:
        phase_file = _phase_context(repo, phase)
        store = CacheStore.for_phase(phase)
        if isinstance(store, Refusal):
            raise CronFailure(store, "Check the beads cache and phase configuration, then retry.")
        if hook == "cron.stop":
            try:
                return _stop_check(phase, phase_file, store)
            finally:
                store.cache.close()
        if not callable(decide):
            store.cache.close()
            raise TypeError("lite cron decision function is unavailable")
        return _tick(phase, repo, store, phase_file, decide)
    except CronFailure as error:
        if hook == "cron.stop":
            raise
        return {"result": "refused", "message": error.message()}


def handle_cron(envelope: dict[str, Any], repo: Path | None = None, decide=None) -> dict[str, Any]:
    caller = envelope.get("caller")
    identity = caller.get("identity") if isinstance(caller, dict) else None
    if not isinstance(identity, str) or not identity.strip():
        refusal = Refusal(ErrorId.REQUEST_INVALID, field="caller.identity", cause="missing caller identity")
        failure = CronFailure(refusal, "Provide caller.identity in the ATM request, then retry.")
        if envelope.get("hook") == "cron.stop":
            raise failure
        return {"result": "refused", "message": failure.message()}
    with caller_identity(identity):
        return _handle_cron(envelope, repo, decide)


def main(decide) -> None:
    try:
        from atm_bd.doctor import doctor_reply

        raw = sys.stdin.read()
        doctor = doctor_reply(raw)
        print(json.dumps(doctor if doctor is not None else handle_cron(json.loads(raw), decide=decide)))
    except (CronFailure, KeyError, TypeError, ValueError, OSError, RuntimeError) as error:
        print(f"cron entry: {type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(1) from error


@dataclass(frozen=True)
class Plan:
    close_ids: tuple[str, ...]
    beads: dict[str, CachedBead]
    children: dict[str, list[str]]


@dataclass(frozen=True)
class AssignContext:
    open_tasks: tuple[TaskFact, ...]
    assigned_beads: tuple[CachedBead, ...]
    agent_roles: Mapping[str, str]


class PassCache(Protocol):
    """Cache operations used by one complete cron pass."""

    def list(self) -> list[CachedBead] | Refusal: ...
    def close(self, bead: CachedBead) -> Refusal | None: ...
    def close_handle(self) -> None: ...


AssignBuilder = Callable[[CachedBead, AssignContext], Assign | Report | None]
AssignGate = Callable[[CachedBead], Report | None]


def plan(beads: Iterable[CachedBead]) -> Plan:
    rows = tuple(beads)
    by_id = {bead.id: bead for bead in rows}
    children: dict[str, list[str]] = {}
    parents: dict[str, str] = {}
    blocked_targets: dict[str, list[str]] = {}
    for bead in rows:
        for blocker in bead.open_blockers:
            blocked_targets.setdefault(blocker, []).append(bead.id)
        if bead.parent_id in by_id:
            children.setdefault(bead.parent_id, []).append(bead.id)
            parents[bead.id] = bead.parent_id

    remaining = {
        parent: sum(by_id[child].status != Status.CLOSED for child in child_ids)
        for parent, child_ids in children.items()
    }
    remaining_blockers = {bead.id: len(bead.open_blockers) for bead in rows if bead.id in children}
    ready = [
        parent
        for parent, count in remaining.items()
        if count == 0 and remaining_blockers[parent] == 0 and by_id[parent].status != Status.CLOSED
    ]
    heapq.heapify(ready)
    closes: list[str] = []
    while ready:
        bead_id = heapq.heappop(ready)
        closes.append(bead_id)
        parent = parents.get(bead_id)
        if parent is not None:
            remaining[parent] -= 1
            if remaining[parent] == 0 and remaining_blockers[parent] == 0 and by_id[parent].status != Status.CLOSED:
                heapq.heappush(ready, parent)
        for target in blocked_targets.get(bead_id, ()):
            if target in remaining_blockers:
                remaining_blockers[target] -= 1
                if remaining_blockers[target] == 0 and remaining[target] == 0 and by_id[target].status != Status.CLOSED:
                    heapq.heappush(ready, target)
    return Plan(tuple(closes), by_id, children)


def close_pass(cache: PassCache, beads: Iterable[CachedBead]) -> tuple[list[Action], set[str]]:
    """Close finished parents bottom-up and return the ids closed successfully."""
    rows = tuple(beads)
    work = plan(rows)
    failed: set[str] = set()
    closed: set[str] = set()
    actions: list[Action] = []
    for bead_id in work.close_ids:
        bead = work.beads[bead_id]
        if any(child_id in failed for child_id in work.children.get(bead_id, ())) or any(
            blocker in failed for blocker in bead.open_blockers
        ):
            failed.add(bead_id)
            continue
        refusal = cache.close(bead)
        if refusal is not None:
            phase = getattr(cache, "phase", None)
            text = refusal.message()
            actions.append(Report(f"cron:close:{bead_id}", "cache", bead_id, f"{phase}: {text}" if phase else text))
            failed.add(bead_id)
        else:
            closed.add(bead_id)
    return actions, closed


def assign_pass(
    cache: PassCache,
    tasks: Iterable[TaskFact] | None,
    build_assign: AssignBuilder,
    *,
    beads: Iterable[CachedBead] | None = None,
    closed_ids: set[str] | None = None,
    uncapped_roles: Collection[str] = (),
    agent_roles: Mapping[str, str] | None = None,
    gate_assign: AssignGate | None = None,
) -> list[Action]:
    """Assign ready work through a profile builder.

    When a close pass already listed the cache, pass its rows and successful
    close ids to avoid another read. Standalone calls list the cache once.
    """
    if beads is None:
        beads = cache.list()
        if isinstance(beads, Refusal):
            phase = getattr(cache, "phase", None)
            text = cast(Refusal, beads).message()
            return [Report("cron:read", "cache", None, f"{phase}: {text}" if phase else text)]
    rows = tuple(beads)
    if tasks is None:
        return []
    tasks = tuple(task for task in tasks if task.state != TaskState.COMPLETE)
    closed_after = {bead.id for bead in rows if bead.status == Status.CLOSED}
    closed_after.update(closed_ids or ())
    tasked_beads = {task.bead_id for task in tasks if task.bead_id is not None}
    ready = [
        bead
        for bead in rows
        if bead.status == Status.OPEN
        and bead.id not in tasked_beads
        and all(blocker in closed_after for blocker in bead.open_blockers)
    ]

    queued: dict[str, int] = {}
    for task in tasks:
        if task.state != TaskState.COMPLETE:
            queued[task.assignee] = queued.get(task.assignee, 0) + 1
    ready.sort(key=lambda bead: (bead.assignee or "", bead.priority, bead.id))
    actions: list[Action] = []
    assigned_beads: list[CachedBead] = []
    roles = agent_roles or {}
    for bead in ready:
        if gate_assign is not None:
            held = gate_assign(bead)
            if held is not None:
                actions.append(held)
                continue
        if not bead.assignee:
            context = AssignContext(tasks, tuple(assigned_beads), roles)
            if build_assign(bead, context) is not None:
                actions.append(Report(f"cron:params:{bead.id}", "config", bead.id, "bead has no assignee"))
            continue
        agent = bead.assignee
        if roles.get(agent) not in uncapped_roles and queued.get(agent, 0) >= 2:
            continue
        context = AssignContext(tasks, tuple(assigned_beads), roles)
        action = build_assign(bead, context)
        if action is None:
            continue
        if isinstance(action, Assign) and action.to != bead.assignee:
            actions.append(
                Report(
                    f"cron:assign-mismatch:{bead.id}",
                    "config",
                    bead.id,
                    f"builder assigned {action.to}, but bead assignee is {bead.assignee}",
                )
            )
            continue
        actions.append(action)
        if isinstance(action, Assign):
            queued[agent] = queued.get(agent, 0) + 1
            assigned_beads.append(bead)
    return actions
