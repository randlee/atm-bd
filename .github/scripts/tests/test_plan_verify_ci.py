"""Exercise the actual CI shell block with controlled commands and files."""

import os
import subprocess
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_plan_verify_requires_export_before_invoking_verify(tmp_path):
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    block = workflow.split("      - name: Verify committed phase exports\n", 1)[
        1
    ].split("      - name: Ruff\n", 1)[0]
    script = textwrap.dedent(block.split("        run: |\n", 1)[1])
    bindir = tmp_path / "bin"
    bindir.mkdir()
    for name, body in {
        "git": "printf '%s\\n' .atm-bd/phase-test.toml\n",
        "uv": "printf '%s\\n' \"$*\" > invoked\n",
    }.items():
        tool = bindir / name
        tool.write_text("#!/bin/sh\n" + body)
        tool.chmod(0o755)
    env = {**os.environ, "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}"}
    config = tmp_path / ".atm-bd/phase-test.toml"
    config.parent.mkdir()
    config.write_text('plan = "docs/plans/phase-test/phase-test.jsonl"\n')
    result = subprocess.run(
        ["bash", "-c", script],
        check=False,
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "PLAN_EXPORT_MISSING" in result.stderr
    assert "atm-bd plan-export --phase test" in result.stderr
    assert "commit docs/plans/phase-test/phase-test.beads.jsonl" in result.stderr
    assert not (tmp_path / "invoked").exists()
    plan = tmp_path / "docs/plans/phase-test/phase-test.beads.jsonl"
    plan.parent.mkdir(parents=True)
    plan.write_text("{}\n")
    result = subprocess.run(
        ["bash", "-c", script],
        check=False,
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert (
        "verify --phase test --plan docs/plans/phase-test/phase-test.beads.jsonl"
        in (tmp_path / "invoked").read_text()
    )
