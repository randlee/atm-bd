"""ATM cron entry: one tick syncs the cache, collects facts, decides and encodes the actions."""

from __future__ import annotations

import json
import math
import os
import sys
from collections.abc import Mapping
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from atm_bd_types import ErrorId, Refusal

from atm_bd import DEFAULT_SYNC_TIMEOUT_SECONDS, refresh
from atm_bd.cron_errors import CronFailure, start_failure
from atm_bd.identity import caller_identity

CRON_TIMEOUT_MS = 30000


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


def _phase_context(repo: Path, phase: str):
    from atm_bd.store.phase import PhaseFilesCli

    path = repo / ".atm-bd" / f"phase-{phase}.toml"
    value = PhaseFilesCli().load(str(path), None)
    if isinstance(value, Refusal):
        raise CronFailure(value, "Fix the phase file and installed profile, then retry.")
    return value


def _tick(
    phase: str,
    repo: Path,
    store,
    phase_file,
    decide,
    sync_timeout_seconds: float = DEFAULT_SYNC_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    from atm_bd.cron_collect import collect, load_params
    from atm_bd.cron_execute import acknowledge_outputs, execute

    try:
        gate = _tick_sync_gate(phase, store, sync_timeout_seconds)
        if isinstance(gate, dict):
            return gate
        facts = collect(phase, phase_file, store, repo)
    finally:
        store.cache.close()
    skill = repo / ".claude" / "skills" / phase_file.key("profile")
    state_dir = repo / ".atm-bd" / "state" / f"phase-{phase}"
    actions = decide(facts, load_params(skill))
    outcomes = execute(actions, repo, skill, state_dir, phase_file.phase_lead, phase_file.key("team"))
    output = [_escalation_output(item) for item in gate.escalations]
    for outcome in outcomes:
        if outcome.refusal is not None:
            output.append({"kind": "error", "body": start_failure(outcome.refusal).message()})
        elif outcome.output is not None:
            output.append(outcome.output)
    assigns = [outcome.atm_action for outcome in outcomes if outcome.kind == "ACTION"]
    reply: dict[str, Any] = {"result": "handled", "atm-action": assigns} if assigns else {"result": "pass-through"}
    if output:
        reply["cron-output"] = output[:32]  # ATM's limit
    _ack_escalations(phase, gate.escalations)
    acknowledge_outputs(outcomes, state_dir)
    return reply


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
    """Run one tick against the phase's store with the profile's decision function."""
    phase = envelope["phase"]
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
        return {"result": "refused", "message": failure.message()}
    try:
        phase_file = _phase_context(repo, phase)
        store = CacheStore.for_phase(phase)
        if isinstance(store, Refusal):
            raise CronFailure(store, "Check the beads cache and phase configuration, then retry.")
        return _tick(phase, repo, store, phase_file, decide, sync_timeout_seconds)
    except CronFailure as error:
        return {"result": "refused", "message": error.message()}


def handle_cron(
    envelope: dict[str, Any],
    repo: Path | None = None,
    decide=None,
    sync_timeout_seconds: float = DEFAULT_SYNC_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    if envelope["hook"] == "cron.stop":
        return {"stop": False}  # no self-stop: only `atm-bd stop` ends the cron
    identity = (envelope.get("caller") or {}).get("identity")
    with caller_identity(identity) if identity else nullcontext():
        return _handle_cron(envelope, repo, decide, sync_timeout_seconds)


def main(decide, sync_timeout_seconds: float | Refusal = DEFAULT_SYNC_TIMEOUT_SECONDS) -> None:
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
