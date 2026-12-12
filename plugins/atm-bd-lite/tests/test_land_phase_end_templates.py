from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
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
    assert "python3" not in text
    assert 'PYTHON=$(cat "$REPO/.atm-bd/python")' in text


def test_phase_report_unignores_only_reports_for_regular_git_add(tmp_path: Path):
    text = (TEMPLATES / "phase-report.xml.j2").read_text(encoding="utf-8")
    block = text.split("# ATM-BD-REPORT-IGNORE-START\n", 1)[1].split(
        "# ATM-BD-REPORT-IGNORE-END", 1
    )[0]
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_text("site/\n", encoding="utf-8")
    relative_phase_dir = "site/reports/v1/atm-bd-lite/phase-p1"
    phase_dir = str(tmp_path / relative_phase_dir)
    script = f'set -euo pipefail\nPHASE_DIR="{phase_dir}"\n{block}'
    subprocess.run(["bash", "-c", script], cwd=tmp_path, check=True)

    report = Path(phase_dir) / "phase.json"
    report.parent.mkdir(parents=True)
    report.write_text("{}\n", encoding="utf-8")
    subprocess.run(["git", "add", phase_dir], cwd=tmp_path, check=True)
    assert (
        subprocess.run(
            ["git", "ls-files", "--error-unmatch", f"{relative_phase_dir}/phase.json"],
            cwd=tmp_path,
            check=False,
            capture_output=True,
        ).returncode
        == 0
    )
    assert (
        subprocess.run(
            ["git", "check-ignore", "--quiet", "--no-index", "site/other.html"],
            cwd=tmp_path,
            check=False,
        ).returncode
        == 0
    )

    with (tmp_path / ".gitignore").open("a", encoding="utf-8") as ignore_file:
        ignore_file.write("site/\n")
    subprocess.run(["bash", "-c", script], cwd=tmp_path, check=True)
    ignore_text = (tmp_path / ".gitignore").read_text(encoding="utf-8")
    assert ignore_text.count("# atm-bd reports: begin") == 1
    assert (
        subprocess.run(
            ["git", "check-ignore", "--quiet", "--no-index", f"{phase_dir}/phase.json"],
            cwd=tmp_path,
            check=False,
        ).returncode
        == 1
    )


def test_land_stack_merges_the_worktree_stack_without_a_number():
    text = (TEMPLATES / "land-assignment.xml.j2").read_text(encoding="utf-8")
    assert "gh stack merge --yes --merge" in text
    assert "required_variables: [task_id, phase, worktree_path]" in text


def test_phase_report_can_publish_while_phase_pr_is_held():
    text = (TEMPLATES / "phase-report.xml.j2").read_text(encoding="utf-8")
    assert "Publish the report even if the phase PR is held unmerged" in text
    assert "without claiming or closing this bead" not in text
    assert "--claim" in text and "atm task start" in text
    assert 'REPORT_ROOT="site/reports/${REPORT_VERSION}/${PROFILE}"' in text
    assert '/phase-${PHASE}"' in text
    assert 'git add "$PHASE_DIR"' in text
    assert 'gh pr create --base develop --head "$REPORT_BRANCH"' in text
    assert "This runs after the phase PR is merged" not in text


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
    tmp_path, branches, base, head
):
    import json
    import tomllib

    profile = TEMPLATES.parent
    variables = json.loads((profile / "tests/phase-end-examples.json").read_text())
    variables.update(branches)
    vars_path = tmp_path / "vars.json"
    vars_path.write_text(json.dumps(variables))
    formula = subprocess.run(
        [
            "sc-compose",
            "render",
            "--strict",
            "--root",
            str(profile),
            "--file",
            str(profile / "formulas/phase-end.formula.toml.j2"),
            "--var-file",
            str(vars_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    steps = {step["id"]: step for step in tomllib.loads(formula.stdout)["steps"]}
    for name in ("land_stack", "create_pr", "complete_pr"):
        assert steps[name]["metadata"]["base_branch"] == base
        assert steps[name]["metadata"]["integration_branch"] == head
    vars_path.write_text(
        json.dumps({**steps["create_pr"]["metadata"], "task_id": "task"})
    )
    assignment = subprocess.run(
        [
            "sc-compose",
            "render",
            "--strict",
            "--root",
            str(profile),
            "--file",
            str(TEMPLATES / "land-assignment.xml.j2"),
            "--var-file",
            str(vars_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert f"gh pr create --base '{base}' --head '{head}'" in assignment.stdout
