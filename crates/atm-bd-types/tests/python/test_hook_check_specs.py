"""Exercise every lite hook edge and reject unsafe or malformed specifications."""

import json
import subprocess
from pathlib import Path

import pytest
import yaml
from atm_bd import hook_check
from atm_bd_lite import PhaseProfile

ROOT = Path(__file__).resolve().parents[4] / "plugins/atm-bd-lite"


def test_all_hook_spec_edges():
    spec = yaml.safe_load((ROOT / "diagrams/task-close.yaml").read_text())
    run = PhaseProfile().hook_adapters()["diagrams/task-close.yaml"]
    results = hook_check.check(spec, run)
    assert len(results) == len(hook_check.edges(spec))
    assert all(r["ok"] for r in results), json.dumps([r for r in results if not r["ok"]], indent=2)
    assert "color=red" not in hook_check.dot(spec, results)


def controlled_spec():
    return {
        "hook": "controlled",
        "start": "gate",
        "inputs": {"value": {"values": ["good", "bad"]}},
        "baseline": {"value": "good"},
        "decisions": [
            {
                "id": "gate",
                "ask": "value?",
                "edges": [
                    {"id": "good", "baseline": True, "to": "accept"},
                    {"id": "bad", "given": {"value": "bad"}, "to": "accept"},
                ],
            }
        ],
        "outcomes": {"accept": {"result": "handled"}},
    }


def test_forced_bad_edge_is_red():
    spec = controlled_spec()
    results = hook_check.check(spec, lambda s: {"result": "refused" if s["value"] == "bad" else "handled"})
    assert [r["ok"] for r in results] == [True, False]
    graph = hook_check.dot(spec, results)
    assert "color=red" in next(line for line in graph.splitlines() if 'id="bad"' in line)
    assert "color=red" not in next(line for line in graph.splitlines() if 'id="good"' in line)


@pytest.mark.parametrize(
    "case,code",
    [
        ("value", "SPEC_VALUE"),
        ("target", "SPEC_TARGET"),
        ("unreachable", "SPEC_UNREACHABLE"),
        ("conflict", "SPEC_CONFLICT"),
    ],
)
def test_invalid_specs_refuse_with_remedy(case, code):
    spec = controlled_spec()
    gate = spec["decisions"][0]
    if case == "value":
        gate["edges"][1]["given"]["value"] = "unknown"
    elif case == "target":
        gate["edges"][1]["to"] = "unknown"
    elif case == "unreachable":
        spec["start"] = "accept"
    else:
        gate["edges"][1]["to"] = "child"
        spec["decisions"].append(
            {
                "id": "child",
                "ask": "value?",
                "edges": [
                    {
                        "id": "child.good",
                        "baseline": True,
                        "given": {"value": "good"},
                        "to": "accept",
                    }
                ],
            }
        )
    results = hook_check.check(spec, lambda s: {"result": "handled"})
    refused = [r for r in results if not r["ok"]]
    assert refused
    assert any(f"{code}: " in r["actual"] for r in refused)
    assert "color=red" in hook_check.dot(spec, results)


@pytest.mark.parametrize("command", ["run", "call", "check_output", "Popen", "system"])
def test_adapter_processes_refuse_before_execution(command):
    import os

    def run(scenario):
        if command == "system":
            os.system("bd show controlled")
        else:
            getattr(subprocess, command)(["bd", "show", "controlled"])
        raise AssertionError("process guard did not refuse")

    results = hook_check.check(controlled_spec(), run)
    assert all(not r["ok"] and "ADAPTER_COMMAND:" in r["actual"] for r in results)


def test_compile_reports_each_bad_edge_and_renders_red(tmp_path, monkeypatch):
    from atm_bd import cli, plugins
    from test_transaction_compiler import FIXTURE, _install_fixture

    repo = tmp_path / "repo"
    repo.mkdir()
    _install_fixture(FIXTURE, repo, monkeypatch)
    root = repo / "fixture-package/assets/skills/mini"
    spec = root / "controlled.yaml"
    spec.write_text(yaml.safe_dump(controlled_spec()))

    class Profile:
        def hook_adapters(self):
            return {"controlled.yaml": lambda _: {"result": "refused"}}

    monkeypatch.setattr(plugins, "resolve", lambda *_args: Profile())
    assert cli.compile_profile("mini", repo) == 1
    report = repo / "site/reports" / cli._reports_version(repo) / "mini"
    model = json.loads((report / "compiler.json").read_text())
    mismatches = [issue for issue in model["issues"] if issue["status"] == "HOOK MISMATCH"]
    assert len(mismatches) == 2
    assert {issue["where"] for issue in mismatches} == {"controlled.yaml:good", "controlled.yaml:bad"}
    assert "color=red" in (report / "compiler.html").read_text()


def test_compile_runs_lite_spec(tmp_path, monkeypatch):
    from atm_bd import cli, plugins
    from test_transaction_compiler import FIXTURE, _install_fixture

    repo = tmp_path / "repo"
    repo.mkdir()
    _install_fixture(FIXTURE, repo, monkeypatch)
    diagrams = repo / "fixture-package/assets/skills/mini/diagrams"
    diagrams.mkdir()
    (diagrams / "task-close.yaml").write_text((ROOT / "diagrams/task-close.yaml").read_text())
    monkeypatch.setattr(plugins, "resolve", lambda *_args: PhaseProfile())
    assert cli.compile_profile("mini", repo) == 0
    report = repo / "site/reports" / cli._reports_version(repo) / "mini/compiler.json"
    model = json.loads(report.read_text())
    assert model["link"]["hook_graphs"][0]["path"] == "diagrams/task-close.yaml"
    assert not model["issues"]


def test_compile_profile_without_hook_adapters(tmp_path, monkeypatch, capsys):
    from atm_bd import cli, plugins
    from test_transaction_compiler import FIXTURE, _install_fixture

    repo = tmp_path / "repo"
    repo.mkdir()
    _install_fixture(FIXTURE, repo, monkeypatch)
    monkeypatch.setattr(plugins, "resolve", lambda *_args: object())
    assert cli.compile_profile("mini", repo) == 0
    assert "hooks: no specs" in capsys.readouterr().out
