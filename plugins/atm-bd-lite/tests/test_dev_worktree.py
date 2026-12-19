"""ADR-ABD-0001: task-start runs from the primary checkout."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

TEMPLATE = Path(__file__).resolve().parents[1] / "templates/dev.xml.j2"


@pytest.mark.records("ADR-ABD-0001", "ADR-ABD-0007")
def test_task_start_uses_primary_checkout_template(tmp_path):
    """ADR-ABD-0001, ADR-ABD-0007: resolve task-start from the primary checkout."""
    atm = os.environ.get("ATM_TEST_ATM") or shutil.which("atm")
    if not atm:
        pytest.skip("ATM_TEST_ATM or atm on PATH is required")
    variables = tmp_path / "vars.json"
    variables.write_text(
        json.dumps(
            {
                "templates": ".atm-bd/atm-bd-lite/templates",
                "task_id": "task",
                "phase": "p",
                "profile": "lite",
                "primary": str(tmp_path),
            }
        )
    )
    rendered = subprocess.run(
        [atm, "compose", "--template", str(TEMPLATE), "--vars", str(variables)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    start = re.search(r"```bash\n(.*?)```", rendered, re.DOTALL)
    assert start
    assert f"PRIMARY='{tmp_path}'" in start.group(1)
    assert rendered.count(f"PRIMARY='{tmp_path}'") == 4
    assert "git rev-parse --show-toplevel" not in rendered
    assert '(cd "$PRIMARY" && atm task start "$TASK_ID"' in start.group(1)
    assert "--template .atm-bd/atm-bd-lite/templates/task-start.md.j2" in start.group(1)
    assert "GATE_CANNOT_RUN" not in rendered
