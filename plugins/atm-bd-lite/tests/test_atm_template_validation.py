"""Exercise the ATM CLI's local template admission without delivering messages."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
SHARED = (
    TEMPLATES.parents[2] / "crates/atm-bd-types/python/atm_bd/templates/pr-create.md.j2"
)


def isolated_env(tmp_path):
    runtime = tmp_path / "runtime"
    runtime.mkdir(mode=0o700)
    (tmp_path / ".atm/daemon").mkdir(parents=True, mode=0o700)
    return {
        **os.environ,
        "HOME": str(tmp_path),
        "ATM_HOME": str(tmp_path / ".atm"),
        "XDG_RUNTIME_DIR": str(runtime),
        "ATM_TEAM": "validation",
        "ATM_IDENTITY": "sender",
    }


def assert_preflight_passed(result, expected):
    # ATM 1.7.2 resolves its singleton runtime from the OS account home, not
    # HOME/XDG_RUNTIME_DIR. A clean runner can lack that host runtime directory.
    assert (result.returncode == 3 and expected in result.stderr) or (
        result.returncode == 4
        and "failed to inspect local runtime directory" in result.stderr
    ), result.stderr


@pytest.mark.parametrize(
    "template", sorted(TEMPLATES.glob("*.j2")) + [SHARED], ids=lambda path: path.name
)
def test_template_renders_and_passes_atm_admission(tmp_path, template):
    executable = os.environ.get("ATM_TEST_ATM") or shutil.which("atm")
    if not executable:
        pytest.skip("ATM_TEST_ATM or atm on PATH is required")
    frontmatter = yaml.safe_load(template.read_text().split("---", 2)[1])
    examples = frontmatter.get("metadata", {}).get("examples", {})
    values = examples.get(
        "default",
        {
            "task_id": "test",
            "summary_md": "summary",
            "deliverables": ["done"],
            "generated_by": "sender@validation",
        },
    )
    assert set(frontmatter.get("required_variables", [])) <= values.keys()
    variables = tmp_path / "vars.json"
    variables.write_text(json.dumps(values))
    env = isolated_env(tmp_path)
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
    assert_preflight_passed(result, "self-addressed messages are invalid ATM input")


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
    env = isolated_env(tmp_path)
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
    env = isolated_env(tmp_path)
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
    assert_preflight_passed(result, "was not found in team 'validation'")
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


def test_shared_pr_template_renders_with_agent_identity(tmp_path):
    from atm_bd import PR_CREATE_TEMPLATE

    executable = shutil.which("sc-compose")
    if not executable:
        pytest.skip("sc-compose is required")
    variables = tmp_path / "pr.json"
    variables.write_text(
        json.dumps(
            {
                "task_id": "test-1",
                "summary_md": "A change",
                "deliverables": ["Done"],
                "generated_by": "dev@team",
            }
        )
    )
    output = tmp_path / "pr.md"
    subprocess.run(
        [
            executable,
            "render",
            "--root",
            str(PR_CREATE_TEMPLATE.parent),
            "--file",
            PR_CREATE_TEMPLATE.name,
            "--var-file",
            str(variables),
            "--strict",
            "--output",
            str(output),
        ],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    )
    rendered = output.read_text()
    assert "A change" in rendered and "1. Done" in rendered
    assert "Generated by dev@team" in rendered
