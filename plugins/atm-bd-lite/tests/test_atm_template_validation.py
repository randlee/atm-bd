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
    (tmp_path / ".atm.toml").write_text("[atm]\nmax_message_bytes = 1\n")
    return {
        **os.environ,
        "HOME": str(tmp_path),
        "ATM_HOME": str(tmp_path / ".atm"),
        "XDG_RUNTIME_DIR": str(runtime),
        "ATM_TEAM": "validation",
        "ATM_IDENTITY": "sender",
    }


def assert_preflight_passed(result):
    # Workaround: https://github.com/randlee/atm-core/issues/2703
    # ATM renders and validates the template before checking the message limit.
    # The one-byte limit stops the request locally, before any daemon contact.
    assert result.returncode == 3, result.stderr
    assert "message text exceeds the 1-byte limit" in result.stderr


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
            "root": "x-phase-p",
            "phase": "p",
            "round": 1,
            "integration_branch": "main",
            "worktree_path": str(tmp_path),
            "plans_dir": "plans",
            "requirements_globs": [],
            "adr_globs": [],
            "generated_at": "2026-12-12",
            "verdict": "PASS",
            "validate_plan_md": "passed",
            "findings_blocking": 0,
            "findings_important": 0,
            "findings_minor": 0,
            "findings_md": "none",
            "reviewers_md": "qa",
        },
    )
    assert set(frontmatter.get("required_variables", [])) <= values.keys()
    variables = tmp_path / "vars.json"
    variables.write_text(json.dumps(values))
    env = isolated_env(tmp_path)
    # ATM renders and validates before rejecting the deliberately small limit.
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
    assert_preflight_passed(result)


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


def test_shared_pr_template_renders_with_agent_identity(tmp_path):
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
            str(SHARED.parent),
            "--file",
            SHARED.name,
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
