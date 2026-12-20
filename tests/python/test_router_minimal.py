"""The core router only matches, validates, and calls the profile script."""

import json

import pytest
from atm_bd import plugins, route_hook, routes
from atm_bd.bd import Bd
from atm_bd_types import HookReply, Refusal


class Request:
    phase = "test"
    task_id = "test-phase-test.1"

    def __init__(self, kind="known", values=None):
        self.kind = kind
        self.values = {"phase": "test"} if values is None else values

    def template_type(self):
        return self.kind

    def template_vars(self):
        return self.values


@pytest.fixture
def profile(tmp_path, monkeypatch):
    root = tmp_path / "profile"
    scripts = root / "scripts"
    scripts.mkdir(parents=True)
    (scripts / "model.py").write_text("from atm_bd.models import PhaseVars\nclass Vars(PhaseVars): pass\n")
    (scripts / "good.py").write_text(
        "from atm_bd_types import HookReply\ndef run(req, variables): return HookReply.pass_through()\ndef doctor(): return {'findings': [{'message': 'doctor ran'}]}\n"
    )
    (scripts / "missing.py").write_text(
        "from atm_bd_types import HookReply\ndef run(req, variables): return HookReply.pass_through()\n"
    )
    (root / "profile.toml").write_text(
        '[[routes]]\nhook="task.close"\ntypes=["known"]\nmodel="model:Vars"\nscript="scripts/good.py"\n[[routes]]\nhook="task.start"\ntypes=["start"]\nmodel="model:Vars"\nscript="scripts/missing.py"\n'
    )
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd/phase-test.toml").write_text('[plugin]\nprofile="test"\n')
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(plugins, "registry", lambda: {"test": root})
    return tmp_path


def result(reply):
    if isinstance(reply, Refusal):
        reply = HookReply.refused(reply)
    return json.loads(reply.to_json(None))


def test_router_matches_validates_calls_without_bd(profile, monkeypatch):
    monkeypatch.setattr(Bd, "show", lambda *args: pytest.fail("router must not read bd"))
    assert result(routes.route(Request(), "task.close", profile))["result"] == "pass-through"
    assert result(routes.route(Request("missing"), "task.close", profile))["result"] == "not-applicable"
    assert result(routes.route(Request(None, None), "task.close", profile))["result"] == "not-applicable"
    assert result(routes.route(Request(values={"phase": "other"}), "task.close", profile))["result"] == "not-applicable"
    assert (
        "REQUEST_INVALID"
        in result(routes.route(Request(values={"phase": "test", "certify": 42}), "task.close", profile))["message"]
    )


def test_doctor_calls_modules_and_warns_for_missing_doctor(profile):
    reply = json.loads(route_hook.worker(json.dumps({"hook": "doctor", "phase": "test"})))
    assert reply["success"] is True
    assert {f["message"] for f in reply["findings"]} == {"doctor ran", "scripts/missing.py: doctor not implemented"}
