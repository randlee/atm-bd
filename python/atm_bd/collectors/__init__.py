"""Independent source collectors for atm-bd queues and cron. Each collector module exposes
`collect(...) -> Result`, bounds its own time and never raises: a failure is a Failure value."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from atm_bd.orchestration.command import Output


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


class Fail(Exception):
    """Inside a collector: stops the read with its Failure (and the command's Output, when a command failed)."""

    def __init__(self, failure: Failure, done: Output | None = None) -> None:
        super().__init__(failure.error)
        self.failure, self.done = failure, done


def call(runner, source: str, argv: list[str], fix: str, label: str | None = None, ok=(0,), **options: Any) -> Output:
    """The Output of one bounded command, else Fail."""
    done = runner(argv, **options)
    if done.code not in ok:
        raise Fail(Failure(source, f"{label or ' '.join(argv)}: {done.stderr or f'exit {done.code}'}", fix), done)
    return done


def json_rows(
    runner, source: str, argv: list[str], fix: str, key: str | None = None, **options: Any
) -> list[dict[str, Any]]:
    """A command's JSON array of objects, each with `key` when given, else Fail."""
    label = " ".join(argv)
    try:
        value = json.loads(call(runner, source, argv, fix, **options).stdout or "[]")
    except ValueError as error:
        raise Fail(Failure(source, f"{label}: invalid JSON ({error})", fix)) from error
    if not isinstance(value, list) or any(not isinstance(row, dict) or (key and not row.get(key)) for row in value):
        raise Fail(
            Failure(source, f"{label}: expected a JSON array of objects" + (f" with {key}s" if key else ""), fix)
        )
    return value
