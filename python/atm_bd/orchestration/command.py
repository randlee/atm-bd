"""The one subprocess runner for the source modules: a timeout on every call, and a result value, never a raise."""

from __future__ import annotations

import os
import signal
import subprocess
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TIMEOUT_S = 20
# Exit status a shell uses for "program not found"; a missing or unexecutable program is reported with it.
MISSING_PROGRAM_CODE = 127


@dataclass(frozen=True)
class Output:
    code: int | None  # None: the call timed out
    stdout: str
    stderr: str = ""  # a failed call's stderr, else its stdout, stripped; or what stopped it


def repo_env(**overrides: str) -> dict[str, str]:
    """The child environment for a read the repository decides: the caller's BEADS_DIR would point bd at
    another database, so it is removed; `overrides` (ATM_IDENTITY, ATM_TEAM) replace the caller's."""
    env = {key: value for key, value in os.environ.items() if key != "BEADS_DIR"}
    return env | overrides


def run(
    argv: list[str],
    *,
    cwd: str | Path | None = None,
    timeout_s: float = DEFAULT_TIMEOUT_S,
    env=None,
    popen=subprocess.Popen,
    killpg=os.killpg,
) -> Output:
    pipe = subprocess.PIPE
    try:  # a missing program, or output that is not text, is code 127
        child = popen(argv, cwd=cwd, env=env, stdout=pipe, stderr=pipe, text=True, start_new_session=True)
    except OSError as error:
        return Output(MISSING_PROGRAM_CODE, "", str(error))
    try:
        out, err = child.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        # The child leads its own session: kill the whole group (bd's dolt helpers too) and return at once, never
        # waiting on pipes a grandchild may still hold open.
        try:
            killpg(child.pid, signal.SIGKILL)
        except OSError:
            pass
        child.wait()  # reaps the killed child at once; wait never reads the pipes
        for stream in (child.stdout, child.stderr):
            if stream:
                stream.close()
        return Output(None, "", f"timed out after {timeout_s:g}s")
    except (OSError, UnicodeDecodeError) as error:
        return Output(MISSING_PROGRAM_CODE, "", str(error))
    return Output(child.returncode, out, (err or out).strip())
