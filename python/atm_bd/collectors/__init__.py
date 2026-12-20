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
