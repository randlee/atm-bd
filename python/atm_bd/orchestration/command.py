"""The one subprocess runner for the source modules: a timeout on every call and one failure shape."""

from __future__ import annotations

import os
import signal
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from .result import CommandFailed, Err, Ok, Result, Timeout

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


def run(
    argv: Sequence[str],
    fix: str,
    *,
    cwd: str | Path | None = None,
    timeout_s: float = DEFAULT_TIMEOUT_S,
    ok_codes: tuple[int, ...] = (0,),
    stdin: str | None = None,
    env: Mapping[str, str] | None = None,
    popen=subprocess.Popen,
    killpg=os.killpg,
) -> Result[Output]:
    """Run `argv`; an exit code outside `ok_codes` is CommandFailed carrying stderr (stdout when stderr is empty),
    stripped; an expired timeout is Timeout; a missing program is CommandFailed with code 127; output that does
    not decode is CommandFailed with code -1. `stdin` is sent as text; `env` replaces the child's environment.
    `fix` is the caller's own advice for every failure."""
    command = tuple(argv)
    pipe = subprocess.PIPE
    try:
        child = popen(
            command,
            cwd=cwd,
            env=env,
            stdin=pipe if stdin is not None else None,
            stdout=pipe,
            stderr=pipe,
            text=True,
            start_new_session=True,
        )
    except OSError as error:
        return Err(CommandFailed("command_failed", command, MISSING_PROGRAM_CODE, str(error), fix))
    try:
        out, err = child.communicate(stdin, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        # The child leads its own session: kill the whole group (bd's dolt helpers too) and return at once, never
        # waiting on pipes a grandchild may still hold open.
        try:
            killpg(child.pid, signal.SIGKILL)
        except OSError:
            pass
        return Err(Timeout("timeout", command, timeout_s, fix))
    except UnicodeDecodeError as error:
        return Err(CommandFailed("command_failed", command, NO_EXIT_CODE, str(error), fix))
    code = child.returncode
    if code < 0:
        number = -code
        try:
            name = f"{signal.Signals(number).name} ({number})"
        except ValueError:
            name = str(number)
        return Err(
            CommandFailed(
                "command_failed",
                command,
                code,
                (err or out).strip(),
                f"interrupted by signal {name}; rerun the command",
            )
        )
    if code not in ok_codes:
        return Err(CommandFailed("command_failed", command, code, (err or out).strip(), fix))
    return Ok(Output(code, out))
