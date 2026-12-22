"""The shared bounded subprocess runner `run_result`: bd, ATM CLI calls and the collectors (a timeout on every call
and one failure shape). Owner 12-20 ("option" changes): the cron/hook `run` folded into it."""

from __future__ import annotations

import os
import signal
import subprocess
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Generic, Literal, TypeAlias, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class Ok(Generic[T]):
    value: T


@dataclass(frozen=True)
class CommandFailed:
    kind: Literal["command_failed"]
    argv: tuple[str, ...]
    code: int
    stderr: str
    fix: str


@dataclass(frozen=True)
class Timeout:
    kind: Literal["timeout"]
    argv: tuple[str, ...]
    seconds: float | None
    fix: str


@dataclass(frozen=True)
class Err:
    error: CommandFailed | Timeout


Result: TypeAlias = Ok[T] | Err

# Exit status a shell uses for "program not found"; a missing or unexecutable program is reported with it.
MISSING_PROGRAM_CODE = 127


@dataclass(frozen=True)
class Output:
    code: int
    stdout: str


def repo_env(**overrides: str) -> dict[str, str]:
    """The child environment for a read the repository decides: the caller's BEADS_DIR would point bd at
    another database, so it is removed; `overrides` (ATM_IDENTITY, ATM_TEAM) replace the caller's."""
    return {key: value for key, value in os.environ.items() if key != "BEADS_DIR"} | overrides


def run_result(
    argv: Sequence[str], fix: str, *, cwd=None, timeout_s: float | None = 20, ok_codes=(0,), env=None
) -> Result[Output]:
    """Run `argv`: Ok(Output), or CommandFailed (exit outside `ok_codes`, with stderr or stdout; code 127 for a
    missing program, -1 for output that does not decode) or Timeout, each carrying the caller's `fix`."""
    command = tuple(argv)
    try:
        # WHY (owner): "a cron or hook script must never time out"; a grandchild holding the pipe would keep the
        # call alive past its timeout, so the child leads its own process group and the whole group is killed.
        child = subprocess.Popen(
            command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True
        )
    except OSError as error:
        return Err(CommandFailed("command_failed", command, MISSING_PROGRAM_CODE, str(error), fix))
    try:
        stdout, stderr = child.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        # REQ-ABD-0094: at the time limit the call's whole process group is killed
        os.killpg(child.pid, signal.SIGKILL)
        child.wait()  # reap only: reading the pipes would block on a grandchild that still holds them
        for pipe in (child.stdout, child.stderr):
            pipe.close()  # pyright: ignore[reportOptionalMemberAccess]
        return Err(Timeout("timeout", command, timeout_s, fix))
    except UnicodeDecodeError as error:
        child.kill()
        child.wait()
        return Err(CommandFailed("command_failed", command, -1, str(error), fix))
    code = child.returncode
    if code < 0:
        name = f"{signal.Signals(-code).name} ({-code})" if -code in set(signal.Signals) else str(-code)
        fix = f"interrupted by signal {name}; rerun the command"
    if code < 0 or code not in ok_codes:
        return Err(CommandFailed("command_failed", command, code, (stderr or stdout).strip(), fix))
    return Ok(Output(code, stdout))


def run_by(deadline: float | None, argv: Sequence[str], fix: str, *, runner=None, clock=None, timeout_s=None, **kw):
    """run_result bounded by `deadline` (a time.monotonic value) and `timeout_s`; the one rule for a call with no
    time left before the deadline: it is not run and is a Timeout."""
    # REQ-ABD-0094: limit = min(time left, timeout_s); no time left = Timeout without running
    if deadline is not None:
        left = deadline - (clock or time.monotonic)()
        timeout_s = left if timeout_s is None else min(timeout_s, left)
        if timeout_s <= 0:
            return Err(Timeout("timeout", tuple(argv), 0, fix))
    return (runner or run_result)(argv, fix, timeout_s=timeout_s, **kw)
