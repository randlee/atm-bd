"""The core sends parsed ATM requests to profile handlers."""

import json
import os

from atm_bd.entry import dispatch
from atm_bd_types import Hook, HookReply
from conftest import request_json


def test_hook_dispatch_binds_caller_and_passes_parsed_request(tmp_path, monkeypatch):
    monkeypatch.setenv("ATM_IDENTITY", "ambient")
    observed = []

    def handler(repo, hook, request):
        observed.append((repo, hook, request.task_id, os.environ["ATM_IDENTITY"]))
        return HookReply.pass_through()

    assert json.loads(dispatch(request_json("task.assign", to="dev"), tmp_path, handler)) == {"result": "pass-through"}
    assert observed == [(tmp_path, Hook.TASK_ASSIGN, "bo-3", "qa")]
    assert os.environ["ATM_IDENTITY"] == "ambient"


def test_unknown_hook_refuses_without_profile_execution(tmp_path):
    def handler(*_args):
        raise AssertionError("unsupported hooks cannot reach a profile")

    reply = json.loads(dispatch('{"hook":"unknown"}', tmp_path, handler))
    assert reply["result"] == "refused"
    assert reply["message"].startswith("REQUEST_INVALID:")
