"""The installed role resolver uses the ATM roster and refuses ambiguity."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "python/atm_bd/skills/atm-beads/scripts/resolve-role"


@pytest.mark.parametrize("names", [[], ["reviewer"], ["reviewer", "reviewer-two"]])
def test_resolve_role_uses_roster(tmp_path, names):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd/python").write_text(sys.executable + "\n")
    binary = tmp_path / "bin"
    binary.mkdir()
    atm = binary / "atm"
    atm.write_text('#!/bin/sh\nprintf "%s\\n" "$ROSTER"\n')
    atm.chmod(0o755)
    roster = {"members": [{"name": name, "agent_type": "qa"} for name in names]}
    env = {**os.environ, "PATH": f"{binary}:{os.environ['PATH']}", "ROSTER": json.dumps(roster)}
    result = subprocess.run([str(SCRIPT), "qa"], cwd=tmp_path, env=env, capture_output=True, text=True, check=False)
    if len(names) == 1:
        assert result.returncode == 0
        assert result.stdout.strip() == "reviewer"
    else:
        assert result.returncode == 2
        assert "ATM_UNAVAILABLE" in result.stderr
        assert "qa" in result.stderr
        assert "configure exactly one" in result.stderr
