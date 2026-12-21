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


def run(argv: Sequence[str], fix: str, *, cwd: str | Path | None = None, timeout_s: float = DEFAULT_TIMEOUT_S,
        ok_codes: tuple[int, ...] = (0,), stdin: str | None = None,
        env: Mapping[str, str] | None = None) -> Result[Output]:
    """Run `argv`; an exit code outside `ok_codes` is CommandFailed carrying stderr (stdout when stderr is empty),
    stripped; an expired timeout is Timeout; a missing program is CommandFailed with code 127; output that does
    not decode is CommandFailed with code -1. `stdin` is sent as text; `env` replaces the child's environment.
    `fix` is the caller's own advice for every failure."""
    command = tuple(argv)
    try:
        # Own session, so a timeout kills bd's whole process group (dolt helpers too), not only bd (#609).
        child = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE if stdin is not None else None,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    except OSError as error:
        return Err(CommandFailed("command_failed", command, MISSING_PROGRAM_CODE, str(error), fix))
    try:
        out, err = child.communicate(input=stdin, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except OSError:  # the group already exited
            pass
        child.wait()  # reap; never reads the pipes, which a killed grandchild could have held open
        for stream in (child.stdin, child.stdout, child.stderr):
            if stream:
                stream.close()
        return Err(Timeout("timeout", command, timeout_s, fix))
    except UnicodeDecodeError as error:
        child.kill()
        child.wait()
        return Err(CommandFailed("command_failed", command, NO_EXIT_CODE, str(error), fix))
    done = subprocess.CompletedProcess(command, child.returncode, out, err)
    if done.returncode < 0:
        number = -done.returncode
        try:
            name = f"{signal.Signals(number).name} ({number})"
        except ValueError:
            name = str(number)
        return Err(CommandFailed("command_failed", command, done.returncode, (done.stderr or done.stdout).strip(),
                                 f"interrupted by signal {name}; rerun the command"))
    if done.returncode not in ok_codes:
        return Err(CommandFailed("command_failed", command, done.returncode, (done.stderr or done.stdout).strip(), fix))
    return Ok(Output(done.returncode, done.stdout))
