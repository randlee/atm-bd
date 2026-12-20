from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

from .hook_support import ROOT

TEMPLATES = ROOT / "templates"
PLACEHOLDER = re.compile(
    r"<(stack#|base|pr|full-head-sha|report-commit-sha|pinned-sha|identity|team)>"
)


@pytest.mark.parametrize(
    "name", ["land-assignment.xml.j2", "phase-report.xml.j2", "phase-review.xml.j2"]
)
def test_land_phase_end_templates_have_no_unfilled_placeholders(name):
    text = (TEMPLATES / name).read_text(encoding="utf-8")
    assert PLACEHOLDER.findall(text) == []
    assert "placeholder pending" not in text


def test_phase_report_uses_installed_python_not_find_or_bare_python3():
    text = (TEMPLATES / "phase-report.xml.j2").read_text(encoding="utf-8")
    assert "find ." not in text
    assert 'profile-python.py" atm-bd-lite' in text
    assert ".atm-bd/python" not in text


def test_land_stack_merges_the_worktree_stack_without_a_number():
    text = (TEMPLATES / "land-assignment.xml.j2").read_text(encoding="utf-8")
    assert "gh stack merge --yes --merge" in text
    assert "required_variables: [templates, task_id, phase, worktree_path]" in text


def test_phase_report_can_publish_while_phase_pr_is_held():
    text = (TEMPLATES / "phase-report.xml.j2").read_text(encoding="utf-8")
    assert "Publish the report even if the phase PR is held unmerged" in text
    assert "without claiming or closing this bead" not in text
    assert "--claim" in text and "atm task start" in text
    assert 'REPORT_ROOT="site/reports/${REPORT_VERSION}/${PROFILE}"' in text
    assert '/phase-${PHASE}"' in text
    assert 'git add -f "$PHASE_DIR"' in text
    assert 'gh pr create --base develop --head "$REPORT_BRANCH"' in text
    assert "This runs after the phase PR is merged" not in text


def test_rendered_xml_templates_pass_vars_files_for_task_close(
    tmp_path, compose_render
):
    vars_argument = re.compile(
        r'--vars\s+"(?:\$\{[^}]+\}|\$[A-Z_][A-Z0-9_]*)(?:[^\"]*)"'
    )
    inline_vars = re.compile(r'--vars\s+(?:"(?:\$\(|\{)|\x27(?:\$\(|\{))')
    for template in sorted(TEMPLATES.glob("*.xml.j2")):
        frontmatter = yaml.safe_load(
            template.read_text(encoding="utf-8").split("---", 2)[1]
        )
        examples = (
            frontmatter.get("metadata", {}).get("examples", {}).get("default", {})
        )
        vars_file = tmp_path / f"{template.name}.json"
        vars_file.write_text(json.dumps(examples), encoding="utf-8")
        rendered = compose_render(
            TEMPLATES.parent, f"templates/{template.name}", vars_file
        )
        close_lines = [
            line for line in rendered.stdout.splitlines() if "atm task close " in line
        ]
        assert close_lines, f"expected a rendered task close in {template.name}"
        for line in close_lines:
            assert not inline_vars.search(line), (
                f"inline --vars in {template.name}: {line}"
            )
            assert vars_argument.search(line), (
                f"--vars must receive a file path in {template.name}: {line}"
            )


@pytest.mark.parametrize(
    ("branches", "base", "head"),
    [
        ({}, "develop", "integrate/phase-p1"),
        (
            {"base_branch": "main", "integration_branch": "feat/sandbox-harness"},
            "main",
            "feat/sandbox-harness",
        ),
    ],
)
def test_phase_pr_uses_formula_branch_defaults_and_overrides(
    tmp_path, branches, base, head, compose_render
):
    import json
    import tomllib

    profile = TEMPLATES.parent
    variables = json.loads(
        (Path(__file__).parent / "phase-end-examples.json").read_text()
    )
    variables.update(branches)
    vars_path = tmp_path / "vars.json"
    vars_path.write_text(json.dumps(variables))
    formula = compose_render(profile, "formulas/phase-end.formula.toml.j2", vars_path)
    steps = {step["id"]: step for step in tomllib.loads(formula.stdout)["steps"]}
    for name in ("land_stack", "create_pr", "complete_pr"):
        assert steps[name]["metadata"]["base_branch"] == base
        assert steps[name]["metadata"]["integration_branch"] == head
    vars_path.write_text(
        json.dumps(
            {
                **steps["create_pr"]["metadata"],
                "task_id": "task",
                "templates": "/wheel/templates",
            }
        )
    )
    assignment = compose_render(profile, "templates/land-assignment.xml.j2", vars_path)
    assert f"gh pr create --base '{base}' --head '{head}'" in assignment.stdout


def test_single_layer_phase_lands_its_pr_without_stack():
    text = (TEMPLATES / "land-assignment.xml.j2").read_text()
    assert "exactly one layer" in text and "`stack_number` is null" in text
    assert "sole PR base equals the ledger trunk" in text
    assert "--match-head-commit" in text and "do not call `gh stack merge`" in text


@pytest.mark.records("REQ-ABL-0044")
@pytest.mark.parametrize("name", ["triage.xml.j2", "findings-audit.xml.j2"])
def test_rendered_phase_queries_exclude_anchor_beads(name, tmp_path, compose_render):
    template = TEMPLATES / name
    front = yaml.safe_load(template.read_text(encoding="utf-8").split("---", 2)[1])
    variables = tmp_path / "variables.json"
    variables.write_text(
        json.dumps(front["metadata"]["examples"]["default"]), encoding="utf-8"
    )
    rendered = compose_render(TEMPLATES.parent, f"templates/{name}", variables).stdout
    commands = re.findall(r"\bbd (?:list|ready) -l [^\n]+", rendered)
    assert commands
    assert all(
        "--exclude-label anchor" in command and "-n 0" in command
        for command in commands
    )
