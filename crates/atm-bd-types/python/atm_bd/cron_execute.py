"""Encode one tick's actions: an Assign becomes a task.assign atm-action, a Report becomes cron output.

A Report already output is remembered by key and not repeated.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from atm_bd_types import Assign, ErrorId, Refusal, Report

from atm_bd.cron_errors import CronFailure

PROVIDER_CREATE = "gh pr create --base '{base}' --head '{head}' --title '{title}' --body-file '{body_file}'"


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


@dataclass(frozen=True)
class ActionOutcome:
    action: Assign | Report
    kind: str
    refusal: Refusal | None = None
    output: dict[str, str] | None = None
    atm_action: dict | None = None


def execute(
    actions: list[Assign | Report], repo: Path, skill: Path, state_dir: Path, lead: str, team: str
) -> list[ActionOutcome]:
    """Encode each action once; at most 32 assignments a tick (ATM's limit)."""
    seen = _read_keys(state_dir / "reported-keys.json")
    outcomes: list[ActionOutcome] = []
    for action in actions:
        if action.key in seen:
            continue
        seen.add(action.key)
        if isinstance(action, Report):
            bead = f" ({action.bead_id})" if action.bead_id else ""
            body = f"[{action.queue}]{bead} {action.text}"
            outcomes.append(ActionOutcome(action, "OUTPUT", output={"kind": "message", "body": body}))
        elif sum(outcome.kind == "ACTION" for outcome in outcomes) < 32:
            try:
                wire = _assignment_action(action, repo, skill, lead, team)
            except (OSError, ValueError) as error:
                refusal = Refusal(ErrorId.PHASE_UNREADABLE, path=str(skill / action.template), reason=str(error))
                outcomes.append(ActionOutcome(action, "FAILED", refusal))
                continue
            outcomes.append(ActionOutcome(action, "ACTION", atm_action=wire))
    return outcomes


def acknowledge_outputs(outcomes: list[ActionOutcome], state_dir: Path) -> None:
    """Remember output reports only after their complete reply has been assembled."""
    reports = [outcome.action.key for outcome in outcomes if outcome.kind == "OUTPUT"]
    if reports:
        path = state_dir / "reported-keys.json"
        _write_json(path, sorted(_read_keys(path) | set(reports)))
