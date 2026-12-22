from __future__ import annotations

import ast
import io
import json
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import profile as core_profile
from atm_bd import route_hook, routes
from atm_bd_lite import PhaseProfile
from atm_bd_types import HookReply

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests/python"))
from route_double import ATM_HOOK_MODULE_CONTRACT, atm_envelope, exercise


def test_lite_registers_core_router_and_cron_module(tmp_path):
    phase_file = tmp_path / ".atm-bd/phase-lite.toml"
    phase_file.parent.mkdir()
    phase_file.write_text('phase = "lite"\n')
    cfg = SimpleNamespace(
        phase="lite",
        plugin=SimpleNamespace(profile="atm-bd-lite", settings={}),
        team="team",
        phase_lead="lead",
        external_repo=None,
    )
    ctx = core_profile.context("atm-bd-lite", tmp_path, cfg)
    commands = PhaseProfile().start(ctx)
    route = core_profile.launcher()
    hooks = [
        command for command in commands if "hook" in command and "register" in command
    ]
    assert len(hooks) == 3
    assert all(
        command[command.index("--module") + 1] == str(route) for command in hooks
    )
    cron = next(
        command
        for command in commands
        if command[:4] == ["atm", "cron", "start", "lite"]
    )
    assert cron[cron.index("--module") + 1] == str(route)
    assert cron[cron.index("--arg") + 1].endswith("atm-bd-cron-impl.py")


def test_route_hook_declares_timeout_constants():
    route = Path(__import__("atm_bd").__file__).with_name("route_hook.py").resolve()
    assignments = [
        (target.id, node.value.value)
        for node in ast.parse(route.read_text()).body
        if isinstance(node, ast.Assign)
        and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, int)
        for target in node.targets
    ]
    assert [value for name, value in assignments if name == "TIMEOUT_MS"] == [2500]
    assert [value for name, value in assignments if name == "CRON_TIMEOUT_MS"] == [
        30000
    ]


def test_registered_modules_follow_atm_hook_contract(tmp_path, monkeypatch, capsys):
    phase_file = tmp_path / ".atm-bd/phase-lite.toml"
    phase_file.parent.mkdir()
    phase_file.write_text('phase = "lite"\n')
    config = SimpleNamespace(
        phase="lite",
        plugin=SimpleNamespace(profile="atm-bd-lite", settings={}),
        team="team",
        phase_lead="lead",
        external_repo=None,
    )
    ctx = core_profile.context("atm-bd-lite", tmp_path, config)
    commands = PhaseProfile().start(ctx)
    hooks = [
        command for command in commands if command[:3] == ["atm", "hook", "register"]
    ]
    cron = next(
        command
        for command in commands
        if command[:4] == ["atm", "cron", "start", "lite"]
    )
    modules = [Path(command[command.index("--module") + 1]) for command in hooks]
    cron_hook_module = Path(cron[cron.index("--module") + 1])
    cron_arg = Path(cron[cron.index("--arg") + 1])
    assert hooks and all(module == cron_hook_module for module in modules)
    assert not cron_arg.is_absolute()
    resolved_cron = Path(__import__("atm_bd_lite").__file__).parent.parent / cron_arg
    assert resolved_cron.is_file()

    timeout_contract = ATM_HOOK_MODULE_CONTRACT["timeouts"]

    def constants(module):
        declarations = {}
        for node in ast.parse(module.read_text()).body:
            if isinstance(node, ast.Assign):
                targets, value = node.targets, node.value
            elif isinstance(node, ast.AnnAssign):
                targets, value = [node.target], node.value
            else:
                continue
            for target in targets:
                if isinstance(target, ast.Name):
                    declarations.setdefault(target.id, []).append(value)
        return declarations

    def assert_timeouts(module, expected_timeouts):
        declarations = constants(module)
        for name, expected in expected_timeouts.items():
            values = declarations.get(name, [])
            assert len(values) == 1
            assert isinstance(values[0], ast.Constant) and type(values[0].value) is int
            assert values[0].value == expected

    for module in set(modules):
        assert_timeouts(module, timeout_contract["hook"])
    assert_timeouts(
        cron_hook_module, timeout_contract["hook"] | timeout_contract["cron"]
    )

    contract = ATM_HOOK_MODULE_CONTRACT
    shape = contract["envelope"]

    def invoke(hook, envelope):
        if hook == "doctor":
            assert tuple(envelope) == contract["doctor_envelope"]["fields"]
        else:
            assert tuple(envelope) == shape["fields"]
            assert tuple(envelope["caller"]) == shape["caller_fields"]
            request_fields = (
                shape["cron_request_fields"]
                if hook.startswith("cron.")
                else shape["task_request_fields"]
            )
            assert tuple(envelope["request"]) == request_fields
        argv = (
            contract["argv"]["doctor"]
            if hook == "doctor"
            else [value.format(hook=hook) for value in contract["argv"]["hook"]]
        )
        assert argv == [hook]
        monkeypatch.setattr(sys, "argv", [str(cron_hook_module), "--worker", *argv])
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(envelope)))
        route_hook.main()
        return json.loads(capsys.readouterr().out)

    monkeypatch.setattr(routes, "route", lambda *_args: HookReply.not_applicable())
    for command in hooks:
        hook = command[3]
        assert invoke(hook, atm_envelope(hook)) == {"result": "not-applicable"}
    assert invoke("doctor", atm_envelope("doctor")) == {
        "success": True,
        "message": "ok",
        "findings": [],
    }

    run_path = runpy.run_path
    cron_calls = []

    def invoke_cron(path, run_name):
        assert Path(path) == resolved_cron
        assert run_name == "__main__"
        cron_calls.append(path)
        module = run_path(path, run_name="atm_hook_contract")
        namespace = module["run"].__globals__
        namespace["close_parents"] = lambda *_args, **_kwargs: ([], [])

        class FakeBd:
            def __init__(self, *_args, **_kwargs):
                pass

            def phase(self, _phase, **_kwargs):
                return []

        namespace["Bd"] = FakeBd
        namespace["json_call"] = lambda *_args, **_kwargs: []
        namespace["_raw"] = lambda *_args, **_kwargs: {"phase-lead": "lead"}
        namespace["nag_closed_tasks"] = lambda *_args, **_kwargs: []
        namespace["assign_actions"] = lambda *_args, **_kwargs: ([], [])
        print(json.dumps(module["run"](json.loads(sys.stdin.read()))))

    monkeypatch.setattr(route_hook.runpy, "run_path", invoke_cron)
    request_args = atm_envelope("cron.tick", args=(str(cron_arg),))
    args_path = contract["cron_args_path"]
    args_value = request_args
    for key in args_path:
        args_value = args_value[key]
    assert args_value == [str(cron_arg)]
    assert invoke("cron.tick", request_args) == {"result": "pass-through"}
    assert invoke("cron.stop", atm_envelope("cron.stop", args=(str(cron_arg),))) == {
        "stop": False
    }
    assert cron_calls == [str(resolved_cron), str(resolved_cron)]


@pytest.mark.records("ADR-ABD-0001")
def test_shipped_hook_contract_helper(tmp_path):
    phase = tmp_path / ".atm-bd/phase-lite.toml"
    phase.parent.mkdir()
    phase.write_text('[plugin]\nprofile = "sample"\n')
    launcher = tmp_path / "launcher/route_hook.py"
    launcher.parent.mkdir()
    launcher.write_bytes(Path(route_hook.__file__).read_bytes())
    launcher.with_name("profile-python.py").write_text(
        f"from pathlib import Path as repo_root\ndef selected(repo, profile): return {sys.executable!r}\n"
    )
    cron = tmp_path / "cron.py"
    cron.write_text(
        'import json, sys\nhook = json.load(sys.stdin)["hook"]\nprint(json.dumps({"stop": False} if hook == "cron.stop" else {"result": "pass-through"}))\n'
    )
    replies = exercise(launcher, tmp_path, cron)
    assert (
        replies["doctor"]["success"]
        and replies["cron.tick"]["result"] == "pass-through"
    )
    assert replies["cron.stop"]["stop"] is False and "result" in replies["task.start"]
