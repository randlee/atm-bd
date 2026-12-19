"""The installed role resolver uses the ATM roster and refuses ambiguity."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "python"
OWNER = SOURCE / "atm_bd/skills/atm-beads/scripts/profile-python.py"
SCRIPT = SOURCE / "atm_bd/skills/atm-beads/scripts/resolve-role"


@pytest.mark.parametrize("names", [[], ["reviewer"], ["reviewer", "reviewer-two"]])
def test_resolve_role_uses_roster(tmp_path, names):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".atm-bd/lite/roles").mkdir(parents=True)
    skill = tmp_path / ".claude/skills/lite/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nversion: 1.0\n---\n")
    helper = tmp_path / ".claude/skills/atm-beads/scripts/profile-python.py"
    helper.parent.mkdir(parents=True)
    shutil.copy2(SCRIPT.with_name("profile-python.py"), helper)
    environment = tmp_path / ".local/share/atm-bd/venvs/example-1.0"
    (environment / "bin").mkdir(parents=True)
    (environment / "bin/python").symlink_to(sys.executable)
    metadata = environment / "lib/python3.11/site-packages/example-1.0.dist-info"
    metadata.mkdir(parents=True)
    (metadata / "entry_points.txt").write_text("[atm_bd.plugins]\nlite = module:Profile\n")
    binary = tmp_path / "bin"
    binary.mkdir()
    atm = binary / "atm"
    atm.write_text('#!/bin/sh\nprintf "%s\\n" "$ROSTER"\n')
    atm.chmod(0o755)
    atm_bd = binary / "atm-bd"  # atm-bd root under test: the owner itself, not whichever atm-bd is installed
    atm_bd.write_text(
        f"#!{sys.executable}\nimport pathlib, runpy, sys\n"
        f"print(runpy.run_path({str(OWNER)!r})['primary_root'](pathlib.Path(sys.argv[2] if sys.argv[2:] else '.')))\n"
    )
    atm_bd.chmod(0o755)
    roster = {"members": [{"name": name, "agent_type": "qa"} for name in names]}
    env = {
        **os.environ,
        "HOME": str(tmp_path),
        "PATH": f"{binary}:{os.environ['PATH']}",
        "ROSTER": json.dumps(roster),
        "PYTHONPATH": os.pathsep.join(str(p) for p in sys.path if p),
    }
    result = subprocess.run([str(SCRIPT), "qa"], cwd=tmp_path, env=env, capture_output=True, text=True, check=False)
    if len(names) == 1:
        assert result.returncode == 0
        assert result.stdout.strip() == "reviewer"
    else:
        assert result.returncode == 2
        assert "ATM_UNAVAILABLE" in result.stderr
        assert "qa" in result.stderr
        assert "configure exactly one" in result.stderr
