"""The worker preserves hook-specific refusal remedies."""

import json

import pytest
from atm_bd import route_hook, routes
from atm_bd_types import ErrorId, Refusal
from conftest import request_json


@pytest.mark.parametrize(
    "hook,remedy",
    [
        ("task.start", "Start only your own task."),
        ("task.assign", "Update the bead assignee to match the recipient"),
    ],
)
def test_worker_uses_request_hook_for_refusal(monkeypatch, hook, remedy):
    monkeypatch.setattr(routes, "route", lambda *args: Refusal(ErrorId.TASK_NOT_ASSIGNEE, bead="bead", agent="dev"))
    reply = json.loads(route_hook.worker(request_json(hook)))
    assert reply["result"] == "refused"
    assert remedy in reply["message"]


def test_worker_serializes_parse_refusal_without_hook():
    reply = json.loads(route_hook.worker(json.dumps({"hook": "task.start", "request": {}})))
    assert reply["result"] == "refused"
