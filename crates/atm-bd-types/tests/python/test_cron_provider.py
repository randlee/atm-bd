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
