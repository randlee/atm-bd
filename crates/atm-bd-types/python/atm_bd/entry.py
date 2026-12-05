"""Dispatch one ATM request to the active profile through the shared core."""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from atm_bd_types import ErrorId, Hook, HookReply, HookRequest, Refusal

from . import cron, phase
from .doctor import doctor_reply
from .hook_io import run_hook

_HOOKS = {"task.assign": Hook.TASK_ASSIGN, "task.start": Hook.TASK_START, "task.close": Hook.TASK_CLOSE}


def _profile_handler(repo: Path, hook: Hook, request: HookRequest) -> HookReply:
    from .cli import _load_profile

    config = phase.load(repo, request.phase)
    if isinstance(config, Refusal):
        return HookReply.refused(config)
    loaded = _load_profile(config, repo)
    handler = getattr(loaded.profile, "handle_hook", None)
    if not callable(handler):
        return HookReply.refused(Refusal(ErrorId.PLUGIN_UNAVAILABLE, reason="profile has no hook handler"))
    return handler(hook, request, loaded.context)


def dispatch(raw: str, repo: Path, handler: Callable[[Path, Hook, HookRequest], HookReply] = _profile_handler) -> str:
    doctor = doctor_reply(raw, repo)
    if doctor is not None:
        return json.dumps(doctor)
    try:
        envelope: Any = json.loads(raw)
        name = envelope.get("hook") if isinstance(envelope, dict) else None
    except (TypeError, ValueError):
        name = None
    if isinstance(name, str) and name in ("cron.tick", "cron.stop"):
        return json.dumps(cron.handle_cron(envelope, repo=repo))
    hook = _HOOKS.get(name) if isinstance(name, str) else None
    if hook is None:
        return HookReply.refused(Refusal(ErrorId.REQUEST_INVALID, field="hook")).to_json(Hook.TASK_CLOSE)
    return run_hook(raw, hook, lambda request: handler(repo, hook, request), cwd=repo)


def main() -> None:
    print(dispatch(sys.stdin.read(), Path.cwd().resolve()))


if __name__ == "__main__":
    main()
