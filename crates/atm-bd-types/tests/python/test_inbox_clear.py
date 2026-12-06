"""atm_bd.inbox_clear: one `atm list`, counts read from bucket_counts."""

from __future__ import annotations

import json
import subprocess

import atm_bd
import pytest
from atm_bd_types import ErrorId, Hook, HookReply, Refusal


def atm_list(monkeypatch, stdout: str = "", returncode: int = 0, stderr: str = "", error: Exception | None = None):
    calls: list[list[str]] = []

    def run(args, **_kwargs):
        calls.append(args)
        if error is not None:
            raise error
        return subprocess.CompletedProcess(args, returncode, stdout, stderr)

    monkeypatch.setattr(subprocess, "run", run)
    return calls


@pytest.mark.parametrize("counts", [(0, 0), (3, 0), (0, 2), (5761, 39)])
def test_counts_come_from_bucket_counts_of_exactly_one_atm_list(monkeypatch, counts):
    # One row is listed (--limit 1); the counts are the whole inbox's, not the row count.
    reply = {"count": 1, "rows": [{}], "bucket_counts": {"unread": counts[0], "pending_ack": counts[1], "history": 9}}
    calls = atm_list(monkeypatch, json.dumps(reply))
    assert atm_bd.inbox_clear("dev", "team-a") == counts
    assert calls == [["atm", "list", "dev@team-a", "--json", "--limit", "1"]]


@pytest.mark.parametrize(
    "reply",
    [
        {"stdout": "", "returncode": 1, "stderr": "agent not found"},
        {"error": subprocess.TimeoutExpired("atm", 2.5)},
        {"error": FileNotFoundError("atm")},
        {"stdout": "not json"},
        {"stdout": "[]"},
        {"stdout": "null"},
        {"stdout": json.dumps({"count": 0, "rows": []})},
        {"stdout": json.dumps({"bucket_counts": {"unread": 0}})},
        {"stdout": json.dumps({"bucket_counts": {"unread": "many", "pending_ack": 0}})},
    ],
)
def test_a_failed_or_unreadable_atm_list_is_a_refusal_never_a_clear_inbox(monkeypatch, reply):
    calls = atm_list(monkeypatch, **reply)
    refusal = atm_bd.inbox_clear("dev", "team-a")
    assert isinstance(refusal, Refusal) and refusal.id == ErrorId.CACHE_UNAVAILABLE
    assert len(calls) == 1
    message = json.loads(HookReply.refused(refusal).to_json(Hook.TASK_CLOSE))["message"]
    assert message.startswith("CACHE_UNAVAILABLE: inbox data is unavailable (") and "Retry the close hook." in message
    if "error" not in reply:  # a command that ran names the read and its address
        assert "(atm list dev@team-a: " in message
