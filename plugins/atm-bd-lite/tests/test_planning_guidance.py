"""Check the installed planning guidance and triage report handoff."""

import json
import os
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

PROFILE = Path(__file__).resolve().parents[1]


def test_triage_uses_a_validated_vars_file_before_closing(tmp_path):
    atm = os.environ.get("ATM_TEST_ATM") or shutil.which("atm")
    if not atm:
        pytest.skip("ATM_TEST_ATM or atm on PATH is required")
    variables = tmp_path / "assignment.json"
    variables.write_text(
        json.dumps(
            {
                "templates": "/wheel/templates",
                "task_id": "test",
                "phase": "p",
                "profile": "atm-bd-lite",
            }
        )
    )
    result = subprocess.run(
        [
            atm,
            "compose",
            "--template",
            str(PROFILE / "templates/triage.xml.j2"),
            "--vars",
            str(variables),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    step = ET.fromstring(result.stdout).find("./steps/step[@id='c']")
    assert step is not None and step.text is not None
    command = step.text
    assert 'printf \'%s\\n\' \'{"fixes":["<fix id>"]}\' > "$TRIAGE_VARS"' in command
    assert command.count('--vars "$TRIAGE_VARS"') == 2
    assert (
        command.index("atm compose")
        < command.index("bd close test")
        < command.index("atm task close test")
    )
    assert "set -e" in command

    values = tmp_path / "triage-close.json"
    values.write_text(json.dumps({"fixes": ["fix-1", "fix-2"]}))
    rendered = subprocess.run(
        [
            atm,
            "compose",
            "--template",
            str(PROFILE / "templates/triage-close.md.j2"),
            "--vars",
            str(values),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "fix-1" in rendered.stdout and "fix-2" in rendered.stdout


@pytest.fixture
def installed_pour(tmp_path, monkeypatch):
    from atm_bd import plugins

    monkeypatch.setattr(plugins, "registry", lambda: {"atm-bd-lite": PROFILE})
    plugins.install("atm-bd-lite", tmp_path)
    return tmp_path / ".atm-bd/atm-bd-lite/resources/pour.md"


def test_pour_names_existing_policy_and_project_validation_sources(installed_pour):
    guidance = installed_pour.read_text()
    assert (
        "`policy_path` to the installed `.atm-bd/atm-bd-lite/policy.toml`" in guidance
    )
    assert "repository's documented lint or validation" in guidance
    assert "README, CONTRIBUTING guide, or CI workflow" in guidance
    assert '`lint_command` to the empty string (`""`)' in guidance
    assert "continue without asking the lead to supply one" in guidance


@pytest.mark.parametrize("case", ["valid", "missing", "mismatch"])
def test_pour_parent_check_stops_for_stale_request(tmp_path, case, installed_pour):
    guidance = installed_pour.read_text()
    assert "Before **each** preview and attachment" in guidance
    assert "rerun the parent check" in guidance
    block = guidance.split("```bash\n", 1)[1].split("\n```", 1)[0]
    request = tmp_path / "request.json"
    request.write_text(
        json.dumps(
            {
                "parent": "live",
                "compose_variables": {
                    "parent": "old" if case == "mismatch" else "live"
                },
            }
        )
    )
    binary = tmp_path / "bin"
    binary.mkdir()
    bd = binary / "bd"
    bd.write_text('#!/bin/sh\nprintf "%s\\n" "$BD_ROWS"\n')
    bd.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{binary}:{os.environ['PATH']}",
        "REQUEST": str(request),
        "BD_ROWS": json.dumps([] if case == "missing" else [{"id": "live"}]),
    }
    result = subprocess.run(
        ["bash", "-c", block],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if case == "valid":
        assert result.returncode == 0
    else:
        assert result.returncode != 0
        assert "POUR_PARENT_INVALID" in result.stderr
        assert "Update both request parent fields to the live bead id" in result.stderr


def test_rendered_triage_instructs_lead_to_link_and_record_stack(tmp_path):
    atm = os.environ.get("ATM_TEST_ATM") or shutil.which("atm")
    if not atm:
        pytest.skip("ATM_TEST_ATM or atm on PATH is required")
    variables = tmp_path / "vars.json"
    variables.write_text(
        json.dumps(
            {
                "templates": "/wheel/templates",
                "task_id": "triage",
                "phase": "p1",
                "profile": "lite",
            }
        )
    )
    result = subprocess.run(
        [
            atm,
            "compose",
            "--template",
            str(PROFILE / "templates/triage.xml.j2"),
            "--vars",
            str(variables),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    step = ET.fromstring(result.stdout).find("./steps/step[@id='b']")
    assert step is not None and step.text is not None
    text = step.text
    assert ".claude/skills/sc-gh-stack/references/recipe-link.md" in text
    assert "single stack writer" in text
    assert "First layer:" in text and "stack_number` null" in text
    assert "Do not run `gh stack link`" in text
    assert "gh stack link --base <trunk> <pr1> <pr2>" in text
    assert "gh stack link <stack#> <pr>" in text
    assert "metadata.stack_bead" in text and "stack_number" in text
    assert "if this PR is already in `layers`" in text
    assert "--if-assignee" in text and "release the lock" in text
    assert text.index("First layer:") < text.index("Group the findings")
    assert "do not close triage" in text


def test_phase_end_pour_blocks_all_sprints_until_last_closes(tmp_path):
    import tomllib

    guidance = (PROFILE / "resources/pour.md").read_text()
    block = guidance.rsplit("```bash\n", 1)[1].split("\n```", 1)[0]
    request = tmp_path / "request.json"
    request.write_text(
        json.dumps({"parent": "p1", "ref": "end", "compose_variables": {"phase": "p1"}})
    )
    binary = tmp_path / "bin"
    binary.mkdir()
    bd = binary / "bd"
    bd.write_text("""#!/bin/sh
if [ "$1" = list ]; then
  printf '%s\\n' '[{"id":"p1.s1","labels":["phase-p1","stage:sprint"]},{"id":"p1.s2","labels":["phase-p1","stage:sprint"]}]'
elif [ "$1" = dep ] && [ "$2" = add ]; then
  printf '%s %s\\n' "$3" "$5" >> "$EDGES"
else exit 1; fi
""")
    bd.chmod(0o755)
    edges = tmp_path / "edges"
    env = {
        **os.environ,
        "PATH": f"{binary}:{os.environ['PATH']}",
        "REQUEST": str(request),
        "EDGES": str(edges),
    }
    result = subprocess.run(
        ["bash", "-c", block],
        env=env,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    wired = [line.split() for line in edges.read_text().splitlines()]
    assert wired == [["p1.end-land_stack", "p1.s1"], ["p1.end-land_stack", "p1.s2"]]
    formula = PROFILE / "formulas/phase-end.formula.toml.j2"
    rendered = subprocess.run(
        [
            "sc-compose",
            "render",
            "--root",
            str(PROFILE),
            "--file",
            str(formula),
            "--var-file",
            str(PROFILE / "tests/phase-end-examples.json"),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    steps = tomllib.loads(rendered.stdout)["steps"]
    needs = {step["id"]: step.get("needs", []) for step in steps}
    needs["land_stack"] = ["s1", "s2"]
    for closed in (set(), {"s1"}, {"s2"}):
        assert not [
            step for step, deps in needs.items() if all(dep in closed for dep in deps)
        ]
    assert all(dep in {"s1", "s2"} for dep in needs["land_stack"])
