"""Exercise the ATM CLI's local template admission without delivering messages."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"


@pytest.mark.parametrize(
    "template", sorted(TEMPLATES.glob("*.j2")), ids=lambda path: path.name
)
def test_template_renders_and_passes_atm_admission(tmp_path, template):
    executable = os.environ.get("ATM_TEST_ATM") or shutil.which("atm")
    if not executable:
        pytest.skip("ATM_TEST_ATM or atm on PATH is required")
    frontmatter = yaml.safe_load(template.read_text().split("---", 2)[1])
    values = frontmatter["metadata"]["examples"]["default"]
    assert set(frontmatter.get("required_variables", [])) <= values.keys()
    variables = tmp_path / "vars.json"
    variables.write_text(json.dumps(values))
    env = {
        **os.environ,
        "HOME": str(tmp_path),
        "ATM_HOME": str(tmp_path / ".atm"),
        "ATM_TEAM": "validation",
        "ATM_IDENTITY": "sender",
    }
    # ATM renders and validates before rejecting this self-addressed dry-run locally.
    result = subprocess.run(
        [
            executable,
            "send",
            "sender@validation",
            "--template",
            str(template),
            "--vars",
            str(variables),
            "--dry-run",
            "--json",
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 3, result.stderr
    assert "self-addressed messages are invalid ATM input" in result.stderr


def test_atm_admission_rejects_dotted_variable_before_self_address(tmp_path):
    executable = os.environ.get("ATM_TEST_ATM") or shutil.which("atm")
    if not executable:
        pytest.skip("ATM_TEST_ATM or atm on PATH is required")
    template = tmp_path / "invalid.j2"
    template.write_text(
        "---\nname: invalid\nversion: 1.0.0\nrequired_variables: [provider, provider.create]\n---\n{{ provider.create }}\n"
    )
    variables = tmp_path / "vars.json"
    variables.write_text(json.dumps({"provider": {"create": "example"}}))
    env = {
        **os.environ,
        "HOME": str(tmp_path),
        "ATM_HOME": str(tmp_path / ".atm"),
        "ATM_TEAM": "validation",
        "ATM_IDENTITY": "sender",
    }
    result = subprocess.run(
        [
            executable,
            "send",
            "sender@validation",
            "--template",
            str(template),
            "--vars",
            str(variables),
            "--dry-run",
            "--json",
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "workflow variable names must be bounded identifier names" in result.stderr


def test_lite_dev_assignment_passes_atm_task_assign_preflight(tmp_path):
    executable = os.environ.get("ATM_TEST_ATM") or shutil.which("atm")
    if not executable:
        pytest.skip("ATM_TEST_ATM or atm on PATH is required")
    template = TEMPLATES / "dev.xml.j2"
    frontmatter = yaml.safe_load(template.read_text().split("---", 2)[1])
    variables = tmp_path / "vars.json"
    variables.write_text(json.dumps(frontmatter["metadata"]["examples"]["default"]))
    env = {
        **os.environ,
        "HOME": str(tmp_path),
        "ATM_HOME": str(tmp_path / ".atm"),
        "ATM_TEAM": "validation",
        "ATM_IDENTITY": "sender",
    }
    result = subprocess.run(
        [
            executable,
            "task",
            "assign",
            "receiver@validation",
            "--task-id",
            "test-task",
            "--template",
            str(template),
            "--vars",
            str(variables),
            "--json",
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    # No team is provisioned: the CLI reaches this local roster check only after
    # rendering and validating the assignment template, without delivering it.
    assert result.returncode == 3, result.stderr
    assert "was not found in team 'validation'" in result.stderr
    invalid = tmp_path / "invalid-dev.j2"
    invalid.write_text(
        template.read_text()
        .replace(
            "required_variables: [task_id,",
            "required_variables: [provider, provider.create, task_id,",
        )
        .replace(
            "<profile>{{ profile }}</profile>",
            "<profile>{{ provider.create }}</profile>",
        )
    )
    values = frontmatter["metadata"]["examples"]["default"]
    values["provider"] = {"create": "example"}
    variables.write_text(json.dumps(values))
    args = result.args.copy()
    args[args.index("--template") + 1] = str(invalid)
    rejected = subprocess.run(
        args, cwd=tmp_path, env=env, capture_output=True, text=True, check=False
    )
    assert rejected.returncode != 0
    assert "workflow variable names must be bounded identifier names" in rejected.stderr
