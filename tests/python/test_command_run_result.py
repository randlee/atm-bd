"""run_result with a fake Popen: no real processes, no sleeps."""

from __future__ import annotations

import signal
import subprocess

import pytest
from atm_bd import command
from atm_bd.command import Err, Ok, Output, Timeout


class FakePipe:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


class FakePopen:
    """Records how run_result drives the child; `timeout` makes communicate expire."""

    last: FakePopen | None = None

    def __init__(self, argv, *, timeout: bool, **kwargs) -> None:
        self.argv, self.kwargs, self.timeout = argv, kwargs, timeout
        self.pid, self.returncode, self.waited = 4242, None, False
        self.stdin = FakePipe() if kwargs.get("stdin") is not None else None
        self.stdout, self.stderr = FakePipe(), FakePipe()
        FakePopen.last = self

    def communicate(self, stdin=None, timeout=None):
        if self.timeout:
            raise subprocess.TimeoutExpired(self.argv, timeout)
        self.returncode = 0
        return "out", ""

    def wait(self):
        self.waited = True
        return self.returncode

    def kill(self) -> None:
        pass


def install(monkeypatch, *, timeout: bool) -> list[tuple[int, int]]:
    kills: list[tuple[int, int]] = []
    monkeypatch.setattr(command.subprocess, "Popen", lambda argv, **kw: FakePopen(argv, timeout=timeout, **kw))
    monkeypatch.setattr(command.os, "killpg", lambda pid, sig: kills.append((pid, sig)))
    return kills


def test_timeout_kills_the_process_group_reaps_and_closes_pipes(monkeypatch: pytest.MonkeyPatch) -> None:
    """REQ-ABD-0094: a call at its time limit has its process group killed."""
    # Owner: "a cron or hook script must never time out"; a grandchild holding the pipe must not outlive the timeout.
    kills = install(monkeypatch, timeout=True)
    result = command.run_result(("bd", "list"), "retry", timeout_s=3)
    child = FakePopen.last
    assert child is not None and child.kwargs["start_new_session"] is True
    assert kills == [(4242, signal.SIGKILL)]
    assert child.waited
    assert child.stdout.closed and child.stderr.closed
    assert result == Err(Timeout("timeout", ("bd", "list"), 3, "retry"))


def test_normal_path_returns_output_without_group_kill(monkeypatch: pytest.MonkeyPatch) -> None:
    kills = install(monkeypatch, timeout=False)
    result = command.run_result(("bd", "list"), "retry")
    assert result == Ok(Output(0, "out"))
    assert kills == []
    assert FakePopen.last is not None and FakePopen.last.kwargs["start_new_session"] is True
