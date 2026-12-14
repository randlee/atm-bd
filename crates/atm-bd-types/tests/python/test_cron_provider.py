"""The phase configuration retains its provider section."""

from atm_bd.phase import load
from atm_bd_types import Refusal


def phase(tmp_path, text):
    directory = tmp_path / ".atm-bd"
    directory.mkdir()
    (directory / "phase-x.toml").write_text('phase = "x"\n' + text)
    return tmp_path


AZ = """
[provider]
head = ["az", "head"]
checks = ["az", "checks"]
failing = ["failed"]
pending = ["pending"]
passing = ["succeeded"]
create = "az repos pr create"
"""


def test_a_full_phase_file_with_a_provider_section_loads(tmp_path):
    repo = phase(tmp_path, 'team = "t"\nphase-lead = "lead"\n[plugin]\nprofile = "atm-bd-lite"\n' + AZ)
    config = load(repo, "x")
    assert not isinstance(config, Refusal), config.message()
    assert config.provider is not None and config.provider["passing"] == ["succeeded"]


def test_provider_defaults_to_gh_when_absent(tmp_path):
    from atm_bd.phase import GH_PROVIDER, provider

    repo = phase(tmp_path, "")
    assert provider(repo, "x") == GH_PROVIDER
    assert provider(repo, "x")["create"].startswith("gh pr create")


def test_provider_reads_custom_create_command(tmp_path):
    from atm_bd.phase import provider

    repo = phase(tmp_path, AZ)
    assert provider(repo, "x")["create"] == "az repos pr create"


def test_invalid_provider_is_refused(tmp_path):
    import pytest
    from atm_bd.cron_errors import CronFailure
    from atm_bd.phase import provider

    repo = phase(tmp_path, AZ.replace('create = "az repos pr create"', ""))
    with pytest.raises(CronFailure, match="Set \\[provider\\] create"):
        provider(repo, "x")
