"""Cron action execution adapted from atm-bd-orchestration 9ab8be4 execute.py.

Successful Notify keys persist while still decided; successful Report
keys persist across ticks. Gate-hold reports are always sent and never stored.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from atm_bd_types import Assign, ErrorId, Notify, Refusal, Report

from atm_bd.cron_errors import CronFailure

PROVIDER_CREATE = "gh pr create --base '{base}' --head '{head}' --title '{title}' --body-file '{body_file}'"


def _ephemeral(action) -> bool:
    return isinstance(action, Report) and (
        action.key == "cron:ci-read"
        or (
            action.key.startswith("dispatch-gate:")
            and bool(re.search(r"\bProblem: wave-.+ blocked due to ", action.text))
        )
    )


def _read_keys(path: Path) -> set[str]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list) or any(not isinstance(key, str) for key in raw):
            raise TypeError("reported keys must contain a JSON array of strings")
        return set(raw)
    except FileNotFoundError:
        return set()
    except (OSError, UnicodeError, ValueError, TypeError) as error:
        raise CronFailure(
            Refusal(ErrorId.PHASE_UNREADABLE, path=str(path), reason=str(error)),
            f"repair or delete {path}, then retry.",
        ) from error


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def _load_executed(path: Path) -> tuple[set[str], dict[str, dict]]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if (
            not isinstance(raw, dict)
            or not isinstance(raw.get("sent"), list)
            or not isinstance(raw.get("failures"), dict)
        ):
            raise TypeError("expected sent array and failures object")
        if any(not isinstance(key, str) for key in raw["sent"]):
            raise ValueError("sent must contain string keys")
        for key, value in raw["failures"].items():
            if (
                not isinstance(key, str)
                or not isinstance(value, dict)
                or not isinstance(value.get("attempts"), int)
                or value["attempts"] < 0
                or not isinstance(value.get("error"), str)
                or getattr(ErrorId, value["error"], None) is None
                or not isinstance(value.get("message"), str)
            ):
                raise ValueError("invalid failure record")
        return set(raw["sent"]), raw["failures"]
    except FileNotFoundError:
        return set(), {}
    except (OSError, UnicodeError, ValueError, KeyError, TypeError) as error:
        raise CronFailure(
            Refusal(ErrorId.PHASE_UNREADABLE, path=str(path), reason=str(error)),
            f"repair or delete {path}, then retry.",
        ) from error


def _save_executed(path: Path, sent: set[str], failures: dict[str, dict]) -> None:
    _write_json(path, {"sent": sorted(sent), "failures": failures})


def _action_key(action) -> str:
    return f"notify:{action.to}:{','.join(action.keys)}" if isinstance(action, Notify) else action.key


def _assignment_action(action: Assign, repo: Path, skill: Path, lead: str, team: str) -> dict:
    """Build ATM's task.assign request with the original template source and variables."""
    path = (skill / action.template).resolve(strict=True)
    values: dict[str, object] = {
        "task_id": action.vars.task_id,
        "phase": action.vars.phase,
        "profile": action.vars.profile,
    }
    if path.name == "dev.xml.j2":
        values["provider"] = {"create": PROVIDER_CREATE}
    if action.vars.review is not None:
        review = action.vars.review
        values.update(repo=review.repo, pr_number=review.pr_number, branch=review.branch, commit=review.commit)
    source = {
        "canonical_template_path": str(path),
        "canonical_template_root": str(path.parent),
        "raw_file_bytes": list(path.read_bytes()),
        "input_defaults": {},
        "var_file_values": values,
        "explicit_values": {},
        "environment_values": {},
    }
    return {
        "command": "task.assign",
        "as": lead,
        "request": {
            "home_dir": str(Path.home()),
            "current_dir": str(repo.resolve()),
            "caller_identity": lead,
            "caller_team": team,
            "to": {"agent": action.to},
            "message_source": {"Template": source},
            "classification": {"category": None, "tags": [], "content_format": None},
            "summary_override": None,
            "requires_ack": False,
            "task_id": action.bead_id,
            "dry_run": False,
            "nudge_mode": "deferred",
        },
    }


def _action_command(action, skill: Path, lead: str, team: str) -> tuple[list[str], str]:
    if isinstance(action, Report):
        bead = f" ({action.bead_id})" if action.bead_id else ""
        target = lead if "@" in lead else f"{lead}@{team}"
        return (
            ["atm", "send", target, "--stdin"],
            f"[{action.queue}]{bead} {action.text}",
        )
    if isinstance(action, Notify):
        target = action.to if "@" in action.to else f"{action.to}@{team}"
        return (["atm", "send", target, "--stdin"], "\n".join(action.keys))
    raise TypeError(f"unsupported cron action {action!r}")


def _delivery_error(message: str):
    for token in re.findall(r"\b[A-Z][A-Z0-9_]*\b", message):
        value = getattr(ErrorId, token, None)
        if value is not None:
            return value
    return ErrorId.ATM_UNAVAILABLE


@dataclass(frozen=True)
class ActionOutcome:
    action: object
    kind: str
    refusal: Refusal | None = None
    output: dict[str, str] | None = None
    atm_action: dict | None = None


def execute(actions: list, repo: Path, skill: Path, state_dir: Path, lead: str, team: str) -> list[ActionOutcome]:
    """Run actions and persist successful deliveries, following core's retry ledger."""
    sent_path, reported_path = state_dir / "executed.json", state_dir / "reported-keys.json"
    sent, failures = _load_executed(sent_path)
    reported = _read_keys(reported_path)
    decided = {_action_key(action) for action in actions if not _ephemeral(action)}
    assignment_keys = {_action_key(action) for action in actions if isinstance(action, Assign)}
    active = (sent & decided) - assignment_keys
    remaining = {key: value for key, value in failures.items() if key in decided}
    if active != sent or remaining != failures:
        sent, failures = active, remaining
        _save_executed(sent_path, sent, failures)
    seen = set()
    outcomes = []
    action_count = 0
    for action in actions:
        key = _action_key(action)
        gate = _ephemeral(action)
        if not gate and (key in seen or (key in reported if isinstance(action, Report) else key in sent)):
            continue
        seen.add(key)
        if isinstance(action, Assign):
            if action_count >= 32:
                continue
            try:
                wire = _assignment_action(action, repo, skill, lead, team)
            except (OSError, ValueError) as error:
                outcomes.append(
                    ActionOutcome(
                        action,
                        "FAILED",
                        Refusal(ErrorId.PHASE_UNREADABLE, path=str(skill / action.template), reason=str(error)),
                    )
                )
                continue
            outcomes.append(ActionOutcome(action, "ACTION", atm_action=wire))
            action_count += 1
            continue
        caller = os.environ.get("ATM_IDENTITY", "")
        target = lead if isinstance(action, Report) else action.to if isinstance(action, Notify) else ""
        address = lambda value: value if "@" in value else f"{value}@{team}"
        if target and address(target) == address(caller):
            if isinstance(action, Report):
                bead = f" ({action.bead_id})" if action.bead_id else ""
                body = f"[{action.queue}]{bead} {action.text}"
                kind = "error" if gate else "message"
            else:
                body = "\n".join(action.keys)
                kind = "message"
            outcomes.append(ActionOutcome(action, "OUTPUT", output={"kind": kind, "body": body}))
            continue
        previous = failures.get(key, {}) if not gate else {}
        if previous.get("attempts", 0) >= 3:
            outcomes.append(
                ActionOutcome(
                    action,
                    "FAILED",
                    Refusal(
                        getattr(ErrorId, previous.get("error", "ATM_UNAVAILABLE"), ErrorId.ATM_UNAVAILABLE),
                        reason=f"retry limit reached for {key}: {previous.get('message', '')}",
                    ),
                )
            )
            continue
        args, body = _action_command(action, skill, lead, team)
        try:
            result = subprocess.run(
                args,
                cwd=repo,
                input=body,
                text=True,
                capture_output=True,
                check=False,
                timeout=8,
                env={**os.environ, "ATM_TEAM": team},
            )
            error = "" if result.returncode == 0 else result.stderr.strip() or result.stdout.strip() or "command failed"
        except (OSError, subprocess.SubprocessError) as exc:
            error = str(exc)
        if error:
            error_id = _delivery_error(error)
            if not gate:
                failures[key] = {
                    "attempts": previous.get("attempts", 0) + 1,
                    "error": str(error_id).split(".")[-1],
                    "message": error,
                }
                _save_executed(sent_path, sent, failures)
            outcomes.append(ActionOutcome(action, "FAILED", Refusal(error_id, reason=error)))
            continue
        outcomes.append(ActionOutcome(action, "SENT"))
        if gate:
            continue
        failures.pop(key, None)
        if isinstance(action, Report):
            reported.add(key)
            _write_json(reported_path, sorted(reported))
        else:
            sent.add(key)
        _save_executed(sent_path, sent, failures)
    return outcomes


def acknowledge_outputs(outcomes: list[ActionOutcome], state_dir: Path) -> None:
    """Remember output reports only after their complete reply has been assembled."""
    reports = [
        outcome.action.key
        for outcome in outcomes
        if outcome.kind == "OUTPUT" and isinstance(outcome.action, Report) and not _ephemeral(outcome.action)
    ]
    notices = [
        _action_key(outcome.action)
        for outcome in outcomes
        if (outcome.kind == "OUTPUT" and isinstance(outcome.action, Notify))
    ]
    if reports:
        path = state_dir / "reported-keys.json"
        _write_json(path, sorted(_read_keys(path) | set(reports)))
    if notices:
        path = state_dir / "executed.json"
        sent, failures = _load_executed(path)
        sent.update(notices)
        for key in notices:
            failures.pop(key, None)
        _save_executed(path, sent, failures)
