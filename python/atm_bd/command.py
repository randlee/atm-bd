"""Shared bounded subprocess runners: `run` for bd and ATM CLI calls (cron/hook path), `run_result` for queues
and the collectors (a timeout on every call and one failure shape)."""

from __future__ import annotations

import os
import signal
import subprocess
from collections.abc import Callable, Mapping, Sequence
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
class ParseFailed:
    kind: Literal["parse_failed"]
    source: str
    message: str
    fix: str


@dataclass(frozen=True)
class NotFound:
    kind: Literal["not_found"]
    what: str
    fix: str


@dataclass(frozen=True)
class ConfigInvalid:
    kind: Literal["config_invalid"]
    key: str
    value: str
    fix: str


@dataclass(frozen=True)
class IoFailed:
    kind: Literal["io_failed"]
    path: str
    message: str
    fix: str


Error: TypeAlias = CommandFailed | Timeout | ParseFailed | NotFound | ConfigInvalid | IoFailed


@dataclass(frozen=True)
class Err:
    error: Error


Result: TypeAlias = Ok[T] | Err

DEFAULT_TIMEOUT_S = 20
# Exit status a shell uses for "program not found"; a missing or unexecutable program is reported with it.
MISSING_PROGRAM_CODE = 127
# Output that is not text has no exit status either; the decode failure is reported with this code.
NO_EXIT_CODE = -1


@dataclass(frozen=True)
class Output:
    code: int
    stdout: str


def repo_env(**overrides: str) -> dict[str, str]:
    """The child environment for a read the repository decides: the caller's BEADS_DIR would point bd at
    another database, so it is removed; `overrides` (ATM_IDENTITY, ATM_TEAM) replace the caller's."""
    env = {key: value for key, value in os.environ.items() if key != "BEADS_DIR"}
    return env | overrides


def run_result(
    argv: Sequence[str],
    fix: str,
    *,
    cwd: str | Path | None = None,
    timeout_s: int = DEFAULT_TIMEOUT_S,
    ok_codes: tuple[int, ...] = (0,),
    stdin: str | None = None,
    env: Mapping[str, str] | None = None,
) -> Result[Output]:
    """Run `argv`; an exit code outside `ok_codes` is CommandFailed carrying stderr (stdout when stderr is empty),
    stripped; an expired timeout is Timeout; a missing program is CommandFailed with code 127; output that does
    not decode is CommandFailed with code -1. `stdin` is sent as text; `env` replaces the child's environment.
    `fix` is the caller's own advice for every failure."""
    command = tuple(argv)
    try:
        # WHY (owner): "a cron or hook script must never time out"; a grandchild holding the pipe would keep the
        # call alive past its timeout, so the child leads its own process group and the whole group is killed.
        child = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdin=subprocess.PIPE if stdin is not None else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
    except OSError as error:
        return Err(CommandFailed("command_failed", command, MISSING_PROGRAM_CODE, str(error), fix))
    try:
        stdout, stderr = child.communicate(stdin, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        child.wait()  # reap only: reading the pipes would block on a grandchild that still holds them
        for pipe in (child.stdin, child.stdout, child.stderr):
            if pipe is not None:
                pipe.close()
        return Err(Timeout("timeout", command, timeout_s, fix))
    except UnicodeDecodeError as error:
        child.kill()
        child.wait()
        return Err(CommandFailed("command_failed", command, NO_EXIT_CODE, str(error), fix))
    done = subprocess.CompletedProcess(command, child.returncode, stdout, stderr)
    if done.returncode < 0:
        number = -done.returncode
        try:
            name = f"{signal.Signals(number).name} ({number})"
        except ValueError:
            name = str(number)
        return Err(
            CommandFailed(
                "command_failed",
                command,
                done.returncode,
                (done.stderr or done.stdout).strip(),
                f"interrupted by signal {name}; rerun the command",
            )
        )
    if done.returncode not in ok_codes:
        return Err(CommandFailed("command_failed", command, done.returncode, (done.stderr or done.stdout).strip(), fix))
    return Ok(Output(done.returncode, done.stdout))
