"""Lite formulas render without orchestration-only fields or worktree paths."""

import json
import subprocess
import tomllib
from pathlib import Path

import pytest
import yaml

PROFILE = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("name", ["sprint-group", "finding-group", "phase-end"])
def test_formula_renders_without_removed_variables(tmp_path, name):
    path = PROFILE / f"formulas/{name}.formula.toml.j2"
    text = path.read_text()
    front = yaml.safe_load(text.split("---", 2)[1])
    variables = front["metadata"]["examples"]["default"]
    for key in (
        "lint_command",
        "policy_path",
        "reviewers_round1",
        "worktree",
        "worktree_path",
    ):
        assert key not in variables and key not in front["required_variables"]
        assert key not in text
    if name == "finding-group":
        variables["qa"] = "qa-from-roster"
    varfile = tmp_path / "vars.json"
    varfile.write_text(json.dumps(variables))
    result = subprocess.run(
        [
            "sc-compose",
            "render",
            "--strict",
            *(["--brace-count", "3"] if name != "phase-end" else []),
            "--root",
            str(PROFILE),
            "--file",
            str(path),
            "--var-file",
            str(varfile),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    steps = tomllib.loads(result.stdout)["steps"]
    if name == "finding-group":
        qa = next(step for step in steps if step["id"] == "qa")
        assert qa["assignee"] == "qa-from-roster"
        assert qa["metadata"]["reviewer"] == qa["assignee"]


def test_finding_pour_uses_filing_qa_assignee():
    for path in (PROFILE / "templates/triage.xml.j2", PROFILE / "resources/pour.md"):
        assert "assignee of the QA bead that filed the finding" in path.read_text()


def test_qa_reads_repository_policy():
    text = (PROFILE / "templates/qa.xml.j2").read_text()
    assert (
        "quality policy at the location named by the repository configuration" in text
    )
    assert "apply its lint rules" in text


def test_lite_templates_require_no_worktree_path():
    for path in (PROFILE / "templates").glob("*.xml.j2"):
        assert "worktree_path" not in path.read_text(), path.name
