"""REQ-ABL-0037: returning a claimed task reopens its bead before ATM close."""

import json
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

PROFILE = Path(__file__).resolve().parents[1]


def render(tmp_path, name):
    """REQ-ABL-0037: render lite close guidance with the real template engine."""
    atm = os.environ.get("ATM_TEST_ATM") or shutil.which("atm")
    if not atm:
        pytest.skip("ATM_TEST_ATM or atm on PATH is required")
    variables = tmp_path / "vars.json"
    variables.write_text(
        json.dumps(
            {
                "templates": "/wheel/templates",
                "task_id": "task",
                "phase": "p1",
                "profile": "lite",
                "worktree_path": "/tmp/work",
                "primary": str(tmp_path),
            }
        )
    )
    result = subprocess.run(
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
    )
    return result.stdout


@pytest.mark.parametrize(
    "owner,fail", [("alice", False), ("bob", False), ("alice", True)]
)
@pytest.mark.records("REQ-ABL-0037")
def test_dev_refusal_releases_own_claim_before_task_close(tmp_path, owner, fail):
    """REQ-ABL-0037: an owned claim is returned before the close action."""
    rendered = render(tmp_path, "dev.xml.j2")
    function = re.search(r"refuse\(\) \{\n(.*?)\n\}", rendered, re.DOTALL)
    assert function
    binary = tmp_path / "bin"
    binary.mkdir()
    state = tmp_path / "state.json"
    state.write_text(json.dumps({"status": "in_progress", "assignee": owner}))
    (binary / "bd").write_text("""#!/bin/sh
if [ "$1" = show ]; then jq -c '[.]' "$STATE"; exit; fi
if [ "$1" = update ]; then
  echo update >> "$EVENTS"
  [ "$FAIL_UPDATE" = 0 ] || exit 1
  printf '%s\\n' '{"status":"open","assignee":""}' > "$STATE"
  exit
fi
exit 1
""")
    (binary / "atm").write_text('#!/bin/sh\necho close >> "$EVENTS"\n')
    for path in binary.iterdir():
        path.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{binary}:{os.environ['PATH']}",
        "STATE": str(state),
        "EVENTS": str(tmp_path / "events"),
        "FAIL_UPDATE": str(int(fail)),
        "ATM_IDENTITY": "alice",
        "TASK_ID": "task",
        "PHASE": "lite",
        "PRIMARY": str(tmp_path),
        "SCRATCH": str(tmp_path),
    }
    result = subprocess.run(
        [
            "bash",
            "-c",
            "set -euo pipefail\n" + function.group(0) + '\nrefuse refused "reason"',
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    events = (tmp_path / "events").read_text().splitlines()
    assert events == (
        ["update"] if fail else ["update", "close"] if owner == "alice" else ["close"]
    )
    assert (result.returncode != 0) == fail
    assert json.loads(state.read_text())["assignee"] == (
        "" if owner == "alice" and not fail else owner
    )


@pytest.mark.records("REQ-ABL-0037")
def test_rendered_landing_return_and_lite_guidance_order(tmp_path):
    """REQ-ABL-0037: return steps precede task close in all user guidance."""
    root = ET.fromstring(render(tmp_path, "land-assignment.xml.j2"))
    step = root.find("./steps/step[@id='return']")
    assert step is not None and step.text
    assert (
        step.text.index("bd update")
        < step.text.index("verify with `bd show ")
        < step.text.index("close the ATM task")
    )
    assert (
        "cancelled" in step.text
        and "refused" in step.text
        and "do not close the task" in step.text
    )
    for path in (PROFILE / "SKILL.md", PROFILE / "roles/lead.md"):
        guidance = path.read_text()
        assert guidance.index("reopen and unassign the bead") < guidance.index(
            "close the current ATM task"
        )
