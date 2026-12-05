"""Parse ATM hook requests and bind the caller before invoking a profile handler."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from atm_bd_types import Hook, HookReply, HookRequest, Refusal

from .doctor import doctor_reply
from .identity import caller_identity


def run_hook(
    stdin: str,
    hook: Hook,
    handler: Callable[[HookRequest], HookReply],
    *,
    cwd: Path | None = None,
) -> str:
    """Return one ATM reply; handlers receive a parsed request under its caller identity."""
    doctor = doctor_reply(stdin, cwd)
    if doctor is not None:
        return json.dumps(doctor)
    request = HookRequest.parse(stdin)
    if isinstance(request, Refusal):
        reply = HookReply.refused(request)
    else:
        with caller_identity(request.caller):
            reply = handler(request)
    return reply.to_json(hook)
