"""Shared bounded subprocess runners: `run` for bd and ATM CLI calls (cron/hook path), `run_result` for queues
and the collectors (a timeout on every call and one failure shape)."""

from __future__ import annotations

import os
import signal
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Generic, Literal, TypeAlias, TypeVar

from atm_bd_types import ErrorId, Refusal

CommandRunner = Callable[..., subprocess.CompletedProcess[str]]


def run(
    args: list[str],
    *,
    cwd: Path,
    phase: str,
    error_id: ErrorId,
    timeout: float,
    runner: CommandRunner | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str] | Refusal:
    """Run one CLI command with the framework's common timeout."""
    try:
        return (runner or subprocess.run)(
            args, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, check=False
        )
    except (OSError, subprocess.SubprocessError) as error:
        return Refusal(error_id, phase=phase, reason=str(error) or "command failed")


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
    seconds: int
    fix: str


@dataclass(frozen=True)
class Problem:
    kind: str
    detail: str
    fix: str


Error: TypeAlias = CommandFailed | Timeout | Problem


@dataclass(frozen=True)
class Err:
    error: Error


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
    argv: Sequence[str], fix: str, *, cwd=None, timeout_s: int = 20, ok_codes=(0,), env=None
) -> Result[Output]:
    """Run `argv`: Ok(Output), or CommandFailed (exit outside `ok_codes`, with stderr or stdout; code 127 for a
    missing program, -1 for output that does not decode) or Timeout, each carrying the caller's `fix`."""
    command = tuple(argv)
    # Problem: a phase-file or code-checkout error; kind is not_found, config_invalid, io_failed or parse_failed.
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
