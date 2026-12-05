"""Profile-agnostic cached cron planning, closes, and assignment selection."""

from __future__ import annotations

import copy
import heapq
import json
import math
import os
import re
import sys
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Protocol

from atm_bd_types import Action, Assign, ErrorId, Refusal, Report, Stage, Status, TaskFact, TaskState

from atm_bd import DEFAULT_SYNC_TIMEOUT_SECONDS, refresh
from atm_bd.beads import CachedBead
from atm_bd.cron_errors import CronFailure, start_failure
from atm_bd.identity import caller_identity

CRON_TIMEOUT_MS = 30000
ASSIGNABLE_STAGES = frozenset({Stage.DEV, Stage.FIX, Stage.QA, Stage.REVIEW, Stage.LAND})


@dataclass(frozen=True)
class JournalTickResult:
    escalations: list[dict[str, Any]]
    deferred: bool


def sync_timeout_from_env(environment: Mapping[str, str] | None = None) -> float | Refusal:
    """Read the test-only timeout override, returning an actionable refusal if invalid."""
    name = "ATM_BD_CRON_SYNC_TIMEOUT_SECONDS"
    raw = (os.environ if environment is None else environment).get(name, "4")
    try:
        timeout = float(raw)
    except (TypeError, ValueError):
        timeout = math.nan
    if not math.isfinite(timeout) or timeout <= 0:
        return Refusal(
            ErrorId.PHASE_CONFIG_INVALID,
            cause=f"{name} must be a positive number of seconds, got {raw!r}",
        )
    return timeout


def journal_tick(
    phase: str,
    store: Any,
    sync_timeout_seconds: float = DEFAULT_SYNC_TIMEOUT_SECONDS,
) -> JournalTickResult | Refusal:
    """Drain and refresh before collecting; defer escalation acknowledgement."""
    try:
        escalations = store.drain()
        fresh = refresh(store.cache, phase, sync_timeout_seconds)
        if isinstance(fresh, Refusal):
            return fresh
        return JournalTickResult(escalations, not fresh)
    except Exception as error:  # noqa: BLE001 - the tick reports cache failures as typed refusals.
        return Refusal(ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=f"journal drain or sync failed: {error}")


def _escalation_output(item: dict[str, Any]) -> dict[str, str]:
    reason = item.get("last_error") or "journal write escalated"
    error = "BEAD_RACED" if reason.startswith("BD_CACHE.PRECONDITION:") else "CACHE_UNAVAILABLE"
    return {"kind": "error", "body": f"[cache] ({item['bead']}) {error}: {reason}"}


def _ack_escalations(phase: str, escalations: list[dict[str, Any]]) -> None:
    if not escalations:
        return
    from atm_bd.store.cache import CacheStore

    store = CacheStore.for_phase(phase)
    if isinstance(store, Refusal):
        raise CronFailure(store, "Check the beads cache and phase configuration, then retry.")
    try:
        for item in escalations:
            store.mark_announced(item["seq"])
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as error:
        raise CronFailure(
            Refusal(ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=str(error)),
            "Check the beads cache and retry the tick.",
        ) from error
    finally:
        store.cache.close()


def _pack_output(items: list[dict[str, str]]) -> list[dict[str, str]]:
    """Preserve report text while meeting ATM's 32-item, 65536-byte limits."""
    if len(items) <= 32 and all(0 < len(item["body"].encode("utf-8")) <= 65536 for item in items):
        return items
    result = []
    for kind in ("message", "error"):
        remaining = "\n\n".join(item["body"] for item in items if item["kind"] == kind).encode("utf-8")
        while remaining:
            body = remaining[:65536].decode("utf-8", errors="ignore")
            if not body:
                raise CronFailure(Refusal(ErrorId.REQUEST_INVALID, field="cron-output"), "Fix empty output and retry.")
            result.append({"kind": kind, "body": body})
            remaining = remaining[len(body.encode("utf-8")) :]
    if len(result) > 32:
        raise CronFailure(
            Refusal(ErrorId.REQUEST_INVALID, field="cron-output"),
            "Reduce cron output to at most 32 messages of 65536 bytes, then retry.",
        )
    return result


def _phase_profile(repo: Path, phase: str):
    """Load the profile the phase file names; every profile-specific value comes from it."""
    import tomllib

    from atm_bd import plugins

    path = repo / ".atm-bd" / f"phase-{phase}.toml"
    try:
        with path.open("rb") as source:
            spec = tomllib.load(source)["plugin"]["profile"]
        return plugins.load_profile(spec)
    except plugins.ProfileUnavailable as error:
        raise CronFailure(error.refusal, "Install the profile's package into this interpreter, then retry.") from error
    except (OSError, KeyError, TypeError, ValueError) as error:
        refusal = Refusal(ErrorId.PHASE_CONFIG_INVALID, cause=f"cannot read plugin.profile from {path}: {error}")
        raise CronFailure(refusal, 'Set [plugin] profile = "package:Class" in the phase file, then retry.') from error


def _phase_context(repo: Path, phase: str, profile=None):
    from atm_bd.store.phase import PhaseFilesCli

    profile = profile or _phase_profile(repo, phase)
    path = repo / ".atm-bd" / f"phase-{phase}.toml"
    value = PhaseFilesCli().load(str(path), profile.name())
    if isinstance(value, Refusal):
        raise CronFailure(value, f"Fix the phase file and the installed {profile.skill()} skill, then retry.")
    return value


def _stop_check(
    phase: str,
    phase_file,
    store,
    sync_timeout_seconds: float = DEFAULT_SYNC_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    root = phase_file.key("root")
    if not root:
        raise CronFailure(
            Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="missing plugin.root"),
            "Set plugin.root in the phase file, then retry.",
        )
    try:
        fresh = refresh(store.cache, phase, sync_timeout_seconds)
        if isinstance(fresh, Refusal):
            raise CronFailure(fresh, "Check the beads cache and phase configuration, then retry.")
        if not fresh:
            return {"stop": False}
        reply = store.cache.get(root)
        if reply.get("pending", 0):
            return {"stop": False}
        row = reply["row"]["bead"]
        return {"stop": True, "reason": "phase closed"} if row["status"] == "closed" else {"stop": False}
    except Exception as error:
        if getattr(error, "code", "") == "BD_CACHE.NOT_FOUND":
            raise CronFailure(
                Refusal(ErrorId.PHASE_CONFIG_INVALID, cause=f"plugin.root names missing bead {root}"),
                "Set plugin.root in the phase file to the id of an existing bead, then retry.",
            ) from error
        if isinstance(error, CronFailure):
            raise
        raise CronFailure(
            Refusal(ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=str(error)),
            "Check the beads cache and phase configuration, then retry.",
        ) from error


def _assignment_retry_actions(
    actions: list[Action],
    previous_attempts: set[str],
    previous_retries: set[str],
    cursor: str | None,
) -> tuple[list[Action], set[str], set[str], str | None]:
    """Hold unconfirmed attempts for a report tick; rotate one retry at a time."""
    decided = {action.bead_id for action in actions if isinstance(action, Assign)}
    held = decided & previous_attempts
    retries = (previous_retries | held) & decided
    other = [action for action in actions if not isinstance(action, Assign)]
    fresh = [action for action in actions if isinstance(action, Assign) and action.bead_id not in retries]
    ids = sorted(retries)
    selected = None
    if ids and not held:
        selected = next((bead_id for bead_id in ids if cursor is None or bead_id > cursor), ids[0])
    retry = next((action for action in actions if isinstance(action, Assign) and action.bead_id == selected), None)
    # Delete when atm-core #2664 and #2665 ship: it must run every action and deliver cron-output.
    return [*other, *fresh, *([retry] if retry is not None else [])], retries, held, selected


class TickSnapshot:
    """Reuse the native list filled by refresh for every phase decision."""

    def __init__(self, native):
        self.native = native
        self.reply = None
        self.phase = None

    def __getattr__(self, name):
        return getattr(self.native, name)

    def list(self, phase):
        if self.reply is None:
            self.reply = copy.deepcopy(self.native.list(phase))
            self.phase = phase
        elif self.phase != phase:
            raise ValueError("tick snapshot cannot mix phases")
        return self.reply

    def apply_closed(self, closed):
        for view in self.reply["rows"]:
            if view["bead"]["id"] in closed:
                view["bead"]["status"] = "closed"
            if view.get("blocked") is not None:
                view["blocked"] = [bid for bid in view["blocked"] if bid not in closed]


def _tick(
    phase: str,
    repo: Path,
    store,
    phase_file,
    decide,
    sync_timeout_seconds: float = DEFAULT_SYNC_TIMEOUT_SECONDS,
    profile=None,
) -> dict[str, Any]:
    native = store.cache
    store.cache = TickSnapshot(native)
    try:
        return _tick_snapshot(phase, repo, store, phase_file, decide, sync_timeout_seconds, profile)
    finally:
        store.cache = native
        native.close()


def _tick_snapshot(phase, repo, store, phase_file, decide, sync_timeout_seconds, profile):
    from atm_bd.beads import Cache
    from atm_bd.cron_collect import collect, load_params
    from atm_bd.cron_execute import acknowledge_outputs, execute

    gate = _tick_sync_gate(phase, store, sync_timeout_seconds)
    if isinstance(gate, dict):
        return gate
    escalations = gate.escalations
    cache = Cache(phase, store.cache)
    beads = cache.list()
    if isinstance(beads, Refusal):
        raise start_failure(beads)
    close_actions, _, closed_ids = close_snapshot(cache, beads)
    store.cache.apply_closed(closed_ids)
    from atm_bd.atm import read_team_roles

    team = phase_file.key("team")
    lead = phase_file.phase_lead
    roles = read_team_roles(team, phase, repo)
    if isinstance(roles, Refusal):
        raise start_failure(roles)
    if lead not in roles:
        raise start_failure(Refusal(ErrorId.PHASE_LEAD_NOT_ON_TEAM, agent=lead, team=team, phase=phase))
    facts, ci_error = collect(phase, phase_file, store, repo, closed_ids, roles)
    skill = repo / ".claude" / "skills" / (profile or _phase_profile(repo, phase)).skill()
    params = load_params(skill)
    actions = decide(facts, params)
    if not isinstance(actions, list):
        raise TypeError("cron decide must return a list of actions")
    actions = [*close_actions, *actions]
    completed_tasks = {
        task.bead_id
        for task in (getattr(facts, "tasks", None) or ())
        if task.state == TaskState.COMPLETE and task.bead_id is not None
    }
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
    state_dir = repo / ".atm-bd" / "state" / f"phase-{phase}"
    from atm_bd.assignment import AssignmentAttempts

    attempts = AssignmentAttempts(state_dir)
    actions, held = attempts.select(actions)
    actions = prepare_actions(actions, facts, store, repo, lead)
    outcomes = execute(actions, repo, skill, state_dir, lead, team)
    attempted = {
        outcome.action.bead_id
        for outcome in outcomes
        if outcome.kind == "ACTION" and isinstance(outcome.action, Assign)
    }
    output = [_escalation_output(item) for item in escalations]
    output.extend(
        {
            "kind": "message" if bead_id in completed_tasks else "error",
            "body": (
                f"{bead_id}: previous task complete, bead still open; assigning again"
                if bead_id in completed_tasks
                else f"Assignment for {bead_id} is not confirmed: no open ATM task was found. Check the assignee, template, and ATM action errors; retrying on a later tick."
            ),
        }
        for bead_id in sorted(held)
    )
    for outcome in outcomes:
        if outcome.refusal is not None:
            output.append({"kind": "error", "body": start_failure(outcome.refusal).message()})
        elif outcome.output is not None:
            output.append(outcome.output)
    packed = _pack_output(output)
    actions_to_run = [outcome.atm_action for outcome in outcomes if outcome.kind == "ACTION"]
    reply: dict[str, Any] = (
        {"result": "handled", "atm-action": actions_to_run} if actions_to_run else {"result": "pass-through"}
    )
    if packed:
        reply["cron-output"] = packed
    _ack_escalations(phase, escalations)
    acknowledge_outputs(outcomes, state_dir)
    attempts.acknowledge(attempted)
    return reply


class SnapshotAssignmentStore:
    """Use tick facts for reads and the core store for guarded writes."""

    def __init__(self, beads, store):
        self.beads = {bead.id: bead for bead in beads}
        self.store = store

    def show(self, bead_id):
        return self.beads.get(bead_id) or Refusal(ErrorId.BEAD_NOT_FOUND, bead=bead_id)

    def update(self, patch, actor):
        return self.store.update(patch, actor)


def prepare_actions(actions, facts, store, repo, lead):
    from atm_bd.assignment import prepare_assignment

    if not any(isinstance(action, Assign) for action in actions):
        return actions
    snapshot = SnapshotAssignmentStore(facts.beads or [], store)
    owner = SimpleNamespace(phase=facts.phase_file, repo_root=repo)
    prepared = []
    for action in actions:
        if not isinstance(action, Assign):
            prepared.append(action)
            continue
        result = prepare_assignment(snapshot, owner, action.bead_id, action.to, lead, stages=ASSIGNABLE_STAGES)
        if result is True:
            prepared.append(action)
        else:
            text = result.message() if isinstance(result, Refusal) else "bead is not an assignable phase task"
            prepared.append(Report(f"cron:assign:{action.bead_id}", "cache", action.bead_id, text))
    return prepared


def _tick_sync_gate(phase: str, store, sync_timeout_seconds: float) -> JournalTickResult | dict[str, Any]:
    """Refresh before a tick; return the standard notice when this tick is deferred."""
    tick = journal_tick(phase, store, sync_timeout_seconds)
    if isinstance(tick, Refusal):
        raise CronFailure(tick, "Check the beads cache and journal, then retry.")
    if tick.deferred:
        return {
            "result": "pass-through",
            "cron-output": [
                {
                    "kind": "message",
                    "body": (
                        f"cache sync deferred after {sync_timeout_seconds:g}s; "
                        "no decisions this tick; next tick retries"
                    ),
                }
            ],
        }
    return tick


def _handle_cron(
    envelope: dict[str, Any],
    repo: Path | None = None,
    decide=None,
    sync_timeout_seconds: float = DEFAULT_SYNC_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Handle ATM cron requests using the selected phase's store and its profile's decision function."""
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
        profile = _phase_profile(repo, phase)
        phase_file = _phase_context(repo, phase, profile)
        store = CacheStore.for_phase(phase)
        if isinstance(store, Refusal):
            raise CronFailure(store, "Check the beads cache and phase configuration, then retry.")
        if hook == "cron.stop":
            try:
                return _stop_check(phase, phase_file, store, sync_timeout_seconds)
            finally:
                store.cache.close()
        return _tick(phase, repo, store, phase_file, decide or profile.decide, sync_timeout_seconds, profile)
    except CronFailure as error:
        if hook == "cron.stop":
            raise
        return {"result": "refused", "message": error.message()}


def handle_cron(
    envelope: dict[str, Any],
    repo: Path | None = None,
    decide=None,
    sync_timeout_seconds: float = DEFAULT_SYNC_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    caller = envelope.get("caller")
    identity = caller.get("identity") if isinstance(caller, dict) else None
    if not isinstance(identity, str) or not identity.strip():
        refusal = Refusal(ErrorId.REQUEST_INVALID, field="caller.identity", cause="missing caller identity")
        failure = CronFailure(refusal, "Provide caller.identity in the ATM request, then retry.")
        if envelope.get("hook") == "cron.stop":
            raise failure
        return {"result": "refused", "message": failure.message()}
    with caller_identity(identity):
        return _handle_cron(envelope, repo, decide, sync_timeout_seconds)


def main(decide=None, sync_timeout_seconds: float | Refusal = DEFAULT_SYNC_TIMEOUT_SECONDS) -> None:
    try:
        from atm_bd.doctor import doctor_reply

        raw = sys.stdin.read()
        doctor = doctor_reply(raw)
        if doctor is not None:
            reply = doctor
        elif isinstance(sync_timeout_seconds, Refusal):
            refusal = CronFailure(
                sync_timeout_seconds,
                "Set ATM_BD_CRON_SYNC_TIMEOUT_SECONDS to a positive number of seconds, then retry.",
            )
            reply = {"result": "refused", "message": refusal.message()}
        else:
            reply = handle_cron(json.loads(raw), decide=decide, sync_timeout_seconds=sync_timeout_seconds)
        print(json.dumps(reply))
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


def close_snapshot(cache: PassCache, beads: Iterable[CachedBead]) -> tuple[list[Action], list[CachedBead], set[str]]:
    """Apply successful parent closes to the same snapshot used by dispatch."""
    rows = tuple(beads)
    actions, closed = close_pass(cache, rows)
    updated = [
        replace(
            bead,
            status=Status.CLOSED if bead.id in closed else bead.status,
            open_blockers=tuple(blocker for blocker in bead.open_blockers if blocker not in closed),
        )
        for bead in rows
    ]
    return actions, updated, closed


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
        listed = cache.list()
        if isinstance(listed, Refusal):
            phase = getattr(cache, "phase", None)
            text = listed.message()
            return [Report("cron:read", "cache", None, f"{phase}: {text}" if phase else text)]
        beads = listed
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
