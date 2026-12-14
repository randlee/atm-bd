"""Exercise the CI verify command with a controlled executable."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_ci_invokes_offline_verify_and_propagates_failure(tmp_path):
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    block = workflow.split("      - name: Verify committed phase plans offline\n", 1)[
        1
    ].split("      - name: Ruff\n", 1)[0]
    command = next(
        line.split("run: ", 1)[1] for line in block.splitlines() if "run: " in line
    )
    uv = tmp_path / "uv"
    uv.write_text('#!/bin/sh\nprintf "%s\\n" "$*" > "$RESULT"\nexit "$OUTCOME"\n')
    uv.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
        "GITHUB_WORKSPACE": str(tmp_path),
        "RESULT": str(tmp_path / "invoked"),
        "OUTCOME": "0",
    }
    result = subprocess.run(
        ["sh", "-c", command],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "invoked").read_text().strip().endswith("atm-bd verify --ci")
    env["OUTCOME"] = "7"
    assert (
        subprocess.run(
            ["sh", "-c", command], cwd=tmp_path, env=env, check=False
        ).returncode
        == 7
    )
