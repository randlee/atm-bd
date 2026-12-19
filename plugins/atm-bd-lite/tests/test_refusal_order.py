"""REQ-ABL-0037: return a claimed bead before retrying a refused close."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

PROFILE = Path(__file__).resolve().parents[1]


def render(tmp_path, name):
    """REQ-ABL-0037: render lite close guidance with controlled variables."""
    atm = os.environ.get("ATM_TEST_ATM") or shutil.which("atm")
    if not atm:
        pytest.skip("ATM_TEST_ATM or atm on PATH is required")
    variables = tmp_path / "vars.json"
    variables.write_text(
        json.dumps(
            {
                "templates": ".atm-bd/atm-bd-lite/templates",
                "task_id": "task",
                "phase": "p1",
                "profile": "lite",
                "primary": str(tmp_path),
            }
        )
    )
    return subprocess.run(
        [
            atm,
            "compose",
            "--template",
            str(PROFILE / "templates" / name),
            "--vars",
            str(variables),
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout


@pytest.mark.records("REQ-ABL-0037")
def test_return_claim_before_refused_or_cancelled_close(tmp_path):
    """REQ-ABL-0037: close refuses a claimed bead until its owner returns it."""
    rendered = render(tmp_path, "dev.xml.j2")
    assert rendered.index("bd update <task> --status open") < rendered.index(
        "close the ATM task as `refused` or `cancelled`"
    )
    for path in (PROFILE / "SKILL.md", PROFILE / "roles/lead.md"):
        guidance = path.read_text()
        assert guidance.index("reopen and unassign") < guidance.index(
            "close the current ATM task"
        )
        assert "After the task closes, assign the bead" in guidance
    refusal = (PROFILE / "templates/refuse.md.j2").read_text()
    assert "{{ reason }}" in refusal
    assert "bd update" not in refusal
