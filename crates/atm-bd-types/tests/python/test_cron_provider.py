"""The phase file's shared [provider] section (D-CRON-1, abd-d8h): cron reads CI checks and the PR create command
from it, and a phase without the section keeps the gh commands."""

from __future__ import annotations

from pathlib import Path
import pytest
from atm_bd.cron_errors import CronFailure
from atm_bd.cron_execute import execute
from atm_bd.phase import load, provider
from atm_bd_types import Assign, AssignVars, ErrorId, Refusal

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


def created(tmp_path: Path, monkeypatch) -> str:
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "dev.xml.j2").write_text("dev")
    action = Assign("dev", "dev-agent", "d-1", "dev.xml.j2", AssignVars("d-1", "x", "lite", None, "/w", HEAD))
    outcome = execute([action], tmp_path, tmp_path, tmp_path / "state", "lead", "team")[0]
    assert outcome.atm_action is not None
    return outcome.atm_action["request"]["message_source"]["Template"]["var_file_values"]["provider"]["create"]


def test_a_phase_without_a_provider_section_keeps_the_gh_create_command(tmp_path, monkeypatch):
    repo = phase(tmp_path, None)
    assert created(tmp_path, monkeypatch).startswith("gh pr create --base '{base}'")


def test_a_gh_provider_section_is_read_for_create(tmp_path, monkeypatch):
    repo = phase(tmp_path, GH)
    assert provider(repo, "x")["head"] == ["gh", "pr", "view", "{pr}", "--json", "headRefOid", "--jq", ".headRefOid"]
    assert created(tmp_path, monkeypatch).endswith("--draft")


def test_an_az_provider_section_is_read_for_create(tmp_path, monkeypatch):
    repo = phase(tmp_path, AZ)
    assert provider(repo, "x")["passing"] == ["succeeded"]
    assert created(tmp_path, monkeypatch).startswith("az repos pr create")


def test_a_full_phase_file_with_a_provider_section_loads_and_drives_cron(tmp_path, monkeypatch):
    repo = phase(tmp_path, 'team = "t"\nphase-lead = "lead"\n[plugin]\nprofile = "atm-bd-lite"\n' + AZ)
    config = load(repo, "x")
    assert not isinstance(config, Refusal), config.message()
    assert config.provider is not None and config.provider["passing"] == ["succeeded"]
    assert created(tmp_path, monkeypatch).startswith("az repos pr create")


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
        provider(repo, "x")
    assert failure.value.refusal.id == ErrorId.PHASE_CONFIG_INVALID
    path = repo / ".atm-bd" / "phase-x.toml"
    assert failure.value.remedy == f"Set [provider] {key} to {shape} in {path}, or delete [provider] to use gh."
