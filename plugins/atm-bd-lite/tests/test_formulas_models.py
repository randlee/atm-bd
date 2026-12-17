"""Rendered lite formula beads satisfy the phase bead contracts."""

import json
import subprocess
import tomllib
from pathlib import Path

import pytest
import yaml
from atm_bd.models.beads import validate_phase

FORMULAS = Path(__file__).resolve().parents[1] / "formulas"


@pytest.mark.parametrize("name", ["sprint-group", "finding-group", "phase-end"])
def test_rendered_beads_validate(name, tmp_path):
    path = FORMULAS / f"{name}.formula.toml.j2"
    frontmatter = yaml.safe_load(path.read_text().split("---", 2)[1])
    values = frontmatter["metadata"]["examples"]["default"]
    variables = tmp_path / "variables.json"
    variables.write_text(json.dumps(values))
    command = [
        "sc-compose",
        "render",
        "--strict",
        "--root",
        str(FORMULAS),
        "--file",
        path.name,
        "--var-file",
        str(variables),
    ]
    if name != "phase-end":
        command += ["--brace-count", "3"]
    rendered = subprocess.run(command, check=True, capture_output=True, text=True)
    steps = tomllib.loads(rendered.stdout)["steps"]
    root = "abd-phase-p1"
    beads = [
        {
            "id": root,
            "labels": ["phase-p1", "stage:root"],
            "metadata": {"integration_branch": "integrate/phase-p1"},
        }
    ]
    for step in steps:
        bead = dict(step, id=f"{values['parent']}.{values['ref']}-{step['id']}")
        beads.append(bead)
        assert bead["id"].startswith(root)
        if step["id"] in ("dev", "fix"):
            assert step["metadata"]["line_budget"] == values["line_budget"]
        assert "filed_by" not in step.get("metadata", {})
    assert validate_phase(beads) == []


def test_finding_relations_do_not_reference_removed_field():
    relations = json.loads((FORMULAS / "finding-group.relations.json").read_text())
    assert "filed_by" not in json.dumps(relations)


@pytest.mark.parametrize("name", ["sprint-group", "finding-group"])
def test_budget_is_required(name, tmp_path):
    path = FORMULAS / f"{name}.formula.toml.j2"
    values = yaml.safe_load(path.read_text().split("---", 2)[1])["metadata"][
        "examples"
    ]["default"]
    del values["line_budget"]
    variables = tmp_path / "variables.json"
    variables.write_text(json.dumps(values))
    result = subprocess.run(
        [
            "sc-compose",
            "render",
            "--strict",
            "--root",
            str(FORMULAS),
            "--file",
            path.name,
            "--var-file",
            str(variables),
            "--brace-count",
            "3",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "line_budget" in result.stderr
