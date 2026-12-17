"""Router boundaries with controlled requests, profile tables and bead reads."""

import json

import pytest
from atm_bd import routes
from atm_bd.bd import BdError
from atm_bd_types import HookReply, Refusal


class Request:
    phase = "a"
    task_id = "abc-phase-a.1"

    def __init__(self, kind="known", values=None):
        self.kind = kind
        self.values = {"phase": "a"} if values is None else values

    def template_type(self):
        return self.kind

    def template_vars(self):
        return None if self.kind is None else self.values


class FakeBd:
    def __init__(self, rows):
        self.rows, self.calls = rows, []

    def show(self, ids):
        self.calls.append(ids)
        if isinstance(self.rows, Exception):
            raise self.rows
        return self.rows


@pytest.fixture
def environment(tmp_path, monkeypatch):
    root = tmp_path / ".atm-bd"
    root.mkdir()
    (root / "phase-a.toml").write_text('root = "abc-phase-a"\n[plugin]\nprofile = "first"\n')
    (root / "phase-b.toml").write_text('root = "abc-phase-b"\n[plugin]\nprofile = "second"\n')
    registry = {}
    for name in ("first", "second"):
        assets = tmp_path / name
        scripts = assets / "skills" / name / "scripts"
        scripts.mkdir(parents=True)
        (scripts / f"model_{name}.py").write_text(
            "from atm_bd.models.route_contract import PhaseVars\n"
            "class Vars(PhaseVars):\n"
            "    extra_id: str = 'extra'\n"
            "    def ids(self): return [self.extra_id]\n"
        )
        (scripts / "route.py").write_text(
            "from atm_bd_types import HookReply\ndef run(req, variables, beads): return HookReply.pass_through()\n"
        )
        (assets / "profile.toml").write_text(
            '[[routes]]\nhook = "task.close"\ntypes = ["known", "_"]\n'
            f'model = "model_{name}:Vars"\nscript = "scripts/route.py"\nstages = ["stage:dev"]\n'
        )
        registry[name] = assets
    monkeypatch.setattr(routes.plugins, "registry", lambda: registry)
    return tmp_path, registry


def result(reply):
    if isinstance(reply, Refusal):
        reply = HookReply.refused(reply)
    return json.loads(reply.to_json(None))


def test_exact_and_wildcard_use_one_read(environment):
    repo, _ = environment
    row = {"id": Request.task_id, "metadata": {"phase": "a"}, "labels": ["stage:dev"]}
    for kind in ("known", "anything"):
        bd = FakeBd([row])
        assert result(routes.route(Request(kind), "task.close", repo, bd=bd))["result"] == "pass-through"
        assert bd.calls == [[Request.task_id, "extra"]]


@pytest.mark.parametrize(
    "row",
    [None, {"metadata": {"phase": "b"}, "labels": ["stage:dev"]}, {"metadata": {"phase": "a"}, "labels": ["stage:qa"]}],
)
def test_inapplicable_bead(environment, row):
    repo, _ = environment
    rows = [] if row is None else [dict(row, id=Request.task_id)]
    assert result(routes.route(Request(), "task.close", repo, bd=FakeBd(rows)))["result"] == "not-applicable"


def test_invalid_vars_and_untyped_never_read(environment):
    repo, _ = environment
    bd = FakeBd([])
    assert "REQUEST_INVALID" in result(routes.route(Request(values={}), "task.close", repo, bd=bd))["message"]
    assert "use the template" in result(routes.route(Request(None), "task.close", repo, bd=bd))["message"]
    assert result(routes.route(Request(), "task.start", repo, bd=bd))["result"] == "not-applicable"
    assert not bd.calls


def test_phase_isolation_and_bd_failure(environment):
    repo, _ = environment
    bd = FakeBd(BdError("unavailable"))
    assert "CACHE_UNAVAILABLE" in result(routes.route(Request(), "task.close", repo, bd=bd))["message"]
    request = Request(values={"phase": "b"})
    assert result(routes.route(request, "task.close", repo, bd=bd))["result"] == "not-applicable"
    request.phase, request.task_id = "b", "abc-phase-b.1"
    assert "CACHE_UNAVAILABLE" in result(routes.route(request, "task.close", repo, bd=bd))["message"]


def test_doctor_and_worker_refusal_have_no_stderr(tmp_path):
    import subprocess
    import sys

    from atm_bd import route_hook

    doctor = subprocess.run(
        [sys.executable, str(route_hook.__file__)],
        input='{"hook":"doctor"}',
        capture_output=True,
        text=True,
        check=True,
        cwd=tmp_path,
    )
    assert json.loads(doctor.stdout)["success"] is True
    assert doctor.stderr == ""
    bad = subprocess.run(
        [sys.executable, str(route_hook.__file__), "--worker"],
        input="{",
        capture_output=True,
        text=True,
        check=True,
        cwd=tmp_path,
    )
    assert json.loads(bad.stdout)["result"] == "refused"
    assert bad.stderr == ""
