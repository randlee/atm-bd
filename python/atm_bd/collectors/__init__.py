"""Independent source collectors for atm-bd queues and cron. Each collector module exposes
`collect(...) -> Result`, bounds its own time and never raises: a failure is a Failure value."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Failure:
    source: str
    error: str
    fix: str


@dataclass(frozen=True)
class Result:
    source: str
    data: Any = None
    failure: Failure | None = None


def failed(source: str, what: str, error: Any, fix: str, seconds: float = 0, kind: bool = False) -> Failure:
    """The Failure for a runner Err: `what: <kind> <stderr>` (kind) or `what: <stderr or timed out after Ns>`."""
    stderr, seconds = getattr(error, "stderr", ""), getattr(error, "seconds", seconds)
    text = f"{error.kind} {stderr}".strip() if kind else stderr or f"timed out after {seconds}s"
    return Failure(source, f"{what}: {text}", fix)
