"""Shared hook entry parses once and binds the request identity."""

import json
import os

from atm_bd.hook_io import run_hook
from atm_bd_types import Hook, HookReply
from conftest import request_json


def test_shared_hook_binds_and_restores_caller(monkeypatch):
    monkeypatch.setenv("ATM_IDENTITY", "ambient")
    seen = []

    def handler(request):
        seen.append((request.task_id, os.environ["ATM_IDENTITY"]))
        return HookReply.pass_through()

    reply = json.loads(run_hook(request_json("task.assign", to="dev"), Hook.TASK_ASSIGN, handler))
    assert reply == {"result": "pass-through"}
    assert seen == [("bo-3", "qa")]
    assert os.environ["ATM_IDENTITY"] == "ambient"


def test_shared_hook_refuses_invalid_input_without_running_handler():
    def handler(_request):
        raise AssertionError("invalid request must not reach the profile")

    reply = json.loads(run_hook("{}", Hook.TASK_ASSIGN, handler))
    assert reply["result"] == "refused"
    assert reply["message"].startswith("REQUEST_INVALID:")
