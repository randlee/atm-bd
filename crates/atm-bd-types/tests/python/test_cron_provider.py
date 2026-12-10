"""The phase file's shared [provider] section (D-CRON-1, abd-d8h): cron reads CI checks and the PR create command
from it, and a phase without the section keeps the gh commands."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import cron_collect
from atm_bd.cron_errors import CronFailure
from atm_bd.cron_execute import execute
from atm_bd.phase import load
from atm_bd_types import Assign, AssignVars, CheckState, ErrorId, Refusal

HEAD = "a" * 40
AZ = """
[provider]
head = ["az", "repos", "pr", "show", "--id", "{pr}", "--query", "lastMergeSourceCommit.commitId", "--output", "tsv"]
checks = ["az", "repos", "pr", "status", "list", "--id", "{pr}", "--query", "[].state", "--output", "json"]
failing = ["failed", "error"]
pending = ["notset", "pending", "inprogress"]
passing = ["succeeded"]
create = "az repos pr create --source-branch '{head}' --target-branch '{base}' --title '{title}'"
"""
GH = """
[provider]
head = ["gh", "pr", "view", "{pr}", "--json", "headRefOid", "--jq", ".headRefOid"]
checks = ["gh", "api", "repos/{repo}/commits/{pr}/check-runs", "--jq", "[.check_runs[].conclusion]"]
failing = ["failure"]
pending = [""]
passing = ["success"]
create = "gh pr create --base '{base}' --head '{head}' --title '{title}' --draft"
"""


def phase(tmp_path: Path, section: str | None) -> Path:
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd" / "phase-x.toml").write_text('phase = "x"\n' + (section or ""))
    return tmp_path


def checks(monkeypatch, repo: Path, output: str, repo_name: str | None = None) -> tuple[CheckState, list[list[str]]]:
    calls: list[list[str]] = []

    def command(args: list[str], cwd: Path) -> str:
        calls.append(args)
        return HEAD + "\n" if args == calls[0] else output

    monkeypatch.setattr(cron_collect, "_command", command)
    stack = SimpleNamespace(stack=SimpleNamespace(layers=[SimpleNamespace(pr=7, head=HEAD)]))
    phase_file = SimpleNamespace(key=lambda name: repo_name if name == "repo" else None)
    found = cron_collect.collect_checks(repo, phase_file, stack, cron_collect.provider(repo, "x"))
    return found.state, calls


def created(tmp_path: Path, monkeypatch) -> str:
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "dev.xml.j2").write_text("dev")
    action = Assign("dev", "dev-agent", "d-1", "dev.xml.j2", AssignVars("d-1", "x", "lite", None, "/w", HEAD))
    outcome = execute([action], tmp_path, tmp_path, tmp_path / "state", "lead", "team")[0]
    assert outcome.atm_action is not None
    return outcome.atm_action["request"]["message_source"]["Template"]["var_file_values"]["provider"]["create"]


def test_a_phase_without_a_provider_section_keeps_the_gh_commands(tmp_path, monkeypatch):
    repo = phase(tmp_path, None)
    state, calls = checks(monkeypatch, repo, '["success", "neutral"]', repo_name="o/r")
    view = ["gh", "pr", "view", "7", "--json"]
    rollup = "[.statusCheckRollup[] | .conclusion // .state // .status]"
    assert state == CheckState.PASSING
    assert calls == [
        [*view, "headRefOid", "--jq", ".headRefOid", "--repo", "o/r"],
        [*view, "statusCheckRollup", "--jq", rollup, "--repo", "o/r"],
        [*view, "headRefOid", "--jq", ".headRefOid", "--repo", "o/r"],
    ]
    assert checks(monkeypatch, repo, '["queued"]')[1][0] == [*view, "headRefOid", "--jq", ".headRefOid"]
    assert created(tmp_path, monkeypatch).startswith("gh pr create --base '{base}'")


def test_a_gh_provider_section_is_read_for_checks_and_create(tmp_path, monkeypatch):
    repo = phase(tmp_path, GH)
    state, calls = checks(monkeypatch, repo, '["success", "failure"]', repo_name="o/r")
    assert state == CheckState.FAILING
    assert calls[1] == ["gh", "api", "repos/o/r/commits/7/check-runs", "--jq", "[.check_runs[].conclusion]"]
    assert created(tmp_path, monkeypatch).endswith("--draft")


@pytest.mark.parametrize(
    ("output", "state"),
    [
        ('["succeeded"]', CheckState.PASSING),
        ('["inprogress", "succeeded"]', CheckState.PENDING),
        ("[]", CheckState.NONE),
    ],
)
def test_an_az_provider_section_is_read_for_checks_and_create(tmp_path, monkeypatch, output, state):
    repo = phase(tmp_path, AZ)
    found, calls = checks(monkeypatch, repo, output)
    assert found == state
    assert calls[1] == ["az", "repos", "pr", "status", "list", "--id", "7", "--query", "[].state", "--output", "json"]
    assert created(tmp_path, monkeypatch).startswith("az repos pr create")


def test_a_check_state_outside_the_provider_sets_is_refused(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="unknown check state"):
        checks(monkeypatch, phase(tmp_path, AZ), '["success"]')


def test_a_full_phase_file_with_a_provider_section_loads_and_drives_cron(tmp_path, monkeypatch):
    repo = phase(tmp_path, 'team = "t"\nphase-lead = "lead"\n[plugin]\nprofile = "atm-bd-lite"\n' + AZ)
    config = load(repo, "x")
    assert not isinstance(config, Refusal), config.message()
    assert config.provider is not None and config.provider["passing"] == ["succeeded"]
    assert checks(monkeypatch, repo, '["succeeded"]')[0] == CheckState.PASSING
    assert created(tmp_path, monkeypatch).startswith("az repos pr create")


def test_a_literal_brace_is_written_doubled(tmp_path, monkeypatch):
    repo = phase(tmp_path, AZ.replace('"[].state"', '"[].{{s: state}}"'))
    assert checks(monkeypatch, repo, '["succeeded"]')[1][1][8] == "[].{s: state}"


@pytest.mark.parametrize(
    ("section", "key", "shape"),
    [
        (AZ.replace("create =", "# create ="), "create", "a string"),
        (AZ.replace("head = [", 'head = "az" #'), "head", "an array of strings"),
        (AZ.replace('passing = ["succeeded"]', "passing = [1]"), "passing", "an array of strings"),
    ],
)
def test_an_invalid_provider_section_is_refused_with_its_remedy(tmp_path, section, key, shape):
    repo = phase(tmp_path, section)
    with pytest.raises(CronFailure) as failure:
        cron_collect.provider(repo, "x")
    assert failure.value.refusal.id == ErrorId.PHASE_CONFIG_INVALID
    path = repo / ".atm-bd" / "phase-x.toml"
    assert failure.value.remedy == f"Set [provider] {key} to {shape} in {path}, or delete [provider] to use gh."
