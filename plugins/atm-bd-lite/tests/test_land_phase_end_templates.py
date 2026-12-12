from __future__ import annotations

import re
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
