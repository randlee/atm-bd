# /// script
# requires-python = ">=3.11"
# dependencies = ["atm-bd-types==0.4.0"]
# ///
TIMEOUT_MS = 2500
BD_SHOW_TIMEOUT_SECONDS = 1.5

import json
import subprocess
import sys
import time
import tomllib
from collections.abc import Callable
from pathlib import Path

import atm_bd_types as types
from atm_bd.beads import _not_found
from atm_bd.doctor import doctor_reply


def _assignment_action(row: dict, request, envelope: dict, config, cwd: Path) -> dict | None:
    """Build the next task.assign ATM action with the same policy template used by cron."""
    labels = row.get("labels", [])
    stage = next(
        (label.removeprefix("stage:") for label in labels if isinstance(label, str) and label.startswith("stage:")),
        None,
    )
    template_key = {"dev": "dev_template", "fix": "dev_template", "qa": "qa_template", "land": "land_template"}.get(stage)
    if template_key is None:
        return None
    skill = Path(__file__).resolve().parent.parent
    policy = tomllib.loads((skill / "policy.toml").read_text(encoding="utf-8"))
    template_name = policy.get("params", {}).get(template_key)
    if not isinstance(template_name, str) or not template_name:
        return None
    path = (skill / template_name).resolve(strict=True)
    metadata = row.get("metadata") if isinstance(row.get("metadata"), dict) else {}
    values = {
        "task_id": row["id"],
        "phase": request.phase,
        "profile": "atm-bd-lite",
        "phase_lead": config.phase_lead,
    }
    if stage in ("dev", "fix"):
        values.update(
            worktree_path=metadata.get("worktree", ""),
            base_commit=metadata.get("base_commit", ""),
        )
        from atm_bd.cron_execute import PROVIDER_CREATE

        values["provider"] = {"create": PROVIDER_CREATE}
    else:
        # QA and land assignments consume review facts recorded on the bead.
        review = metadata.get("review") if isinstance(metadata.get("review"), dict) else metadata
        repo = config.plugin.settings.get("repo")
        values.update(
            repo=repo or "",
            pr_number=review.get("pr_number", review.get("pr", "")),
            branch=review.get("branch", ""),
            commit=review.get("commit", review.get("head", "")),
        )
    from atm_bd import template_source

    team = envelope.get("request", {}).get("caller_team", "")
    source = template_source(path, values)
    return {
        "command": "task.assign",
        "as": config.phase_lead,
        "request": {
            "home_dir": str(Path.home()),
            "current_dir": str(cwd.resolve()),
            "caller_identity": config.phase_lead,
            "caller_team": team,
            "to": {"agent": request.caller},
            "message_source": {"Template": source},
            "classification": {"category": None, "tags": [], "content_format": None},
            "summary_override": None,
            "requires_ack": False,
            "task_id": row["id"],
            "dry_run": False,
            "nudge_mode": "deferred",
        },
    }


# fmt: off
def _under(row: dict, root: str, by_id: dict, run: Callable[..., subprocess.CompletedProcess[str]], started: float, clock: Callable[[], float]) -> bool | None:
    parent, seen = row.get("parent"), set()
    while isinstance(parent, str) and parent not in seen:
        if parent == root: return True
        seen.add(parent)
        ancestor = by_id.get(parent)
        if ancestor is None:
            remaining = TIMEOUT_MS / 1000 - (clock() - started)
            if remaining <= 0: return None
            result = run(["bd", "show", parent, "--json"], timeout=remaining, check=False, capture_output=True, text=True)
            if result.returncode: return None
            rows = json.loads(result.stdout)
            if not rows: return None
            ancestor = rows[0]
        parent = ancestor.get("parent")
    return False


def hook(raw: str, run: Callable[..., subprocess.CompletedProcess[str]], clock: Callable[[], float]) -> types.HookReply | str:
    doctor = doctor_reply(raw)
    if doctor is not None:
        return json.dumps(doctor)
    request = types.HookRequest.parse(raw)
    if isinstance(request, types.Refusal):
        return types.HookReply.refused(request)
    envelope = json.loads(raw)
    task_op = envelope.get("request", {}).get("task_op", {})
    if task_op.get("outcome") != "completed":
        return types.HookReply.pass_through()
    path = Path.cwd().resolve() / ".atm-bd" / f"phase-{request.phase}.toml"
    config = types.load_phase_config(str(path))
    if isinstance(config, types.Refusal) or config.plugin.profile != "atm-bd-lite":
        return types.HookReply.not_applicable()
    root = config.plugin.settings.get("root")
    started = clock()
    try:
        bead = run(["bd", "show", request.task_id, "--json"], timeout=BD_SHOW_TIMEOUT_SECONDS, check=False, capture_output=True, text=True)
        if bead.returncode: return types.HookReply.not_applicable() if _not_found(f"{bead.stderr}\n{bead.stdout}") else types.HookReply.refused(types.Refusal(types.ErrorId.CACHE_UNAVAILABLE, phase=request.phase))
        rows = json.loads(bead.stdout)
        if not rows: return types.HookReply.not_applicable()
        if rows[0].get("status") != "closed": return types.HookReply.refused(types.Refusal(types.ErrorId.BEAD_NOT_CLOSED, bead=request.task_id))
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError): return types.HookReply.refused(types.Refusal(types.ErrorId.CACHE_UNAVAILABLE, phase=request.phase))
    try:
        remaining = TIMEOUT_MS / 1000 - (clock() - started)
        if remaining <= 0: return types.HookReply.pass_through()
        ready = run(["bd", "ready", "--json"], timeout=remaining, check=False, capture_output=True, text=True)
        if ready.returncode or not isinstance(root, str) or not root: return types.HookReply.pass_through()
        candidates = json.loads(ready.stdout)
        by_id = {candidate["id"]: candidate for candidate in candidates if isinstance(candidate, dict) and isinstance(candidate.get("id"), str)}
        for row in candidates:
            if not isinstance(row, dict) or row.get("assignee") != request.caller:
                continue
            under = _under(row, root, by_id, run, started, clock)
            if under is None: return types.HookReply.pass_through()
            if not under: continue
            next_bead = row["id"]
            action = _assignment_action(row, request, envelope, config, Path.cwd())
            if action is None:
                continue
            return json.dumps({"result": "handled", "atm-action": [action]})
        return types.HookReply.pass_through()
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError): return types.HookReply.pass_through()


# fmt: on
if __name__ == "__main__":
    reply = hook(sys.stdin.read(), subprocess.run, time.monotonic)
    print(reply if isinstance(reply, str) else reply.to_json(types.Hook.TASK_CLOSE))
