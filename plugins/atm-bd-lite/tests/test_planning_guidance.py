"""Check the installed planning guidance and triage report handoff."""

import json
import os
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

PROFILE = Path(__file__).resolve().parents[1]


def test_triage_uses_a_validated_vars_file_before_closing(tmp_path):
    atm = os.environ.get("ATM_TEST_ATM") or shutil.which("atm")
    if not atm:
        pytest.skip("ATM_TEST_ATM or atm on PATH is required")
    variables = tmp_path / "assignment.json"
    variables.write_text(
        json.dumps({"task_id": "test", "phase": "p", "profile": "atm-bd-lite"})
    )
    result = subprocess.run(
        [
            atm,
            "compose",
            "--template",
            str(PROFILE / "templates/triage.xml.j2"),
            "--vars",
            str(variables),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    step = ET.fromstring(result.stdout).find("./steps/step[@id='c']")
    assert step is not None and step.text is not None
    command = step.text
    assert 'printf \'%s\\n\' \'{"fixes":["<fix id>"]}\' > "$TRIAGE_VARS"' in command
    assert command.count('--vars "$TRIAGE_VARS"') == 2
    assert (
        command.index("atm compose")
        < command.index("bd close test")
        < command.index("atm task close test")
    )
    assert "set -e" in command

    values = tmp_path / "triage-close.json"
    values.write_text(json.dumps({"fixes": ["fix-1", "fix-2"]}))
    rendered = subprocess.run(
        [
            atm,
            "compose",
            "--template",
            str(PROFILE / "templates/triage-close.md.j2"),
            "--vars",
            str(values),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "fix-1" in rendered.stdout and "fix-2" in rendered.stdout


def test_pour_names_existing_policy_and_project_validation_sources():
    guidance = (PROFILE / "resources/pour.md").read_text()
    assert (
        "`policy_path` to the installed `.claude/skills/atm-bd-lite/policy.toml`"
        in guidance
    )
    assert "repository's documented lint or validation" in guidance
    assert "README, CONTRIBUTING guide, or CI workflow" in guidance
    assert "If none is unambiguous, report it as missing" in guidance
