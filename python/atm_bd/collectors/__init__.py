"""Independent source collectors for atm-bd queues and cron. Each collector module exposes
`collect(...) -> Result`, bounds its own time and never raises: a failure is a Failure value."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..command import Timeout


@dataclass(frozen=True)
class Failure:
    source: str
    error: str
    fix: str


@dataclass(frozen=True)
class Result:
    data: Any = None
    failure: Failure | None = None


def failed(source: str, what: str, error: Any, fix: str) -> Failure:
    """The Failure for a runner Err: `what: <stderr>`, `what: exit <code>` or `what: timed out after Ns`."""
    if isinstance(error, Timeout):
        return Failure(source, f"{what}: timed out after {error.seconds}s", fix)
    return Failure(source, f"{what}: {error.stderr or f'exit {error.code}'}", fix)
