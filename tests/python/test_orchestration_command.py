"""command.run's timeout path with a fake Popen: the whole process group is killed and nothing waits on pipes."""

from __future__ import annotations

import signal
import subprocess

from atm_bd.orchestration import command


class Pipe:
    closed = False

    def close(self) -> None:
        self.closed = True


class Child:
    pid, returncode = 4242, 0

    def __init__(self, timeout: bool) -> None:
        self.timeout, self.waited, self.stdout, self.stderr = timeout, 0, Pipe(), Pipe()

    def wait(self):
        self.waited += 1
        return -9

    def communicate(self, timeout=None):
        if self.timeout:
            raise subprocess.TimeoutExpired("bd", timeout)
        return "out", "err"


def test_timeout_kills_the_process_group_and_returns_at_once():
    opened, killed, child = [], [], Child(timeout=True)

    def popen(argv, **options):
        opened.append(options)
        return child

    done = command.run(["bd", "list"], timeout_s=2.5, popen=popen, killpg=lambda *a: killed.append(a))
    assert done == command.Output(None, "", "timed out after 2.5s")
    assert opened[0]["start_new_session"] is True and killed == [(4242, signal.SIGKILL)]
    assert child.waited == 1 and child.stdout.closed and child.stderr.closed  # reaped, pipes closed, never read


def test_finished_child_returns_its_output_and_kills_nothing():
    killed: list = []
    done = command.run(["bd"], popen=lambda argv, **_: Child(timeout=False), killpg=lambda *a: killed.append(a))
    assert done == command.Output(0, "out", "err") and killed == []
