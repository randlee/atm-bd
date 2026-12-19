"""Lite QA files finding beads from the shared atm_bd QA kit, and they meet its schema."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import atm_bd
import pytest
import yaml

pytestmark = pytest.mark.records("ADR-ABD-0004")

KIT = Path(atm_bd.__file__).resolve().parent
QA_KIT = KIT / "qa"
BEAD_SCHEMAS = KIT / "skills" / "atm-beads" / "schemas"

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "qa.xml.j2"


def check(value, schema, defs, where="bead"):
    if "$ref" in schema:
        schema = defs[schema["$ref"].rsplit("/", 1)[1]]
    if "enum" in schema:
        assert value in schema["enum"], where
    kind = schema.get("type")
    if kind == "object":
        assert isinstance(value, dict), where
        for key in schema.get("required", []):
            assert key in value, f"{where}.{key} missing"
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                check(value[key], sub, defs, f"{where}.{key}")
    elif kind == "array":
        assert isinstance(value, list), where
        for i, item in enumerate(value):
            check(item, schema.get("items", {}), defs, f"{where}[{i}]")
    elif kind == "string":
        assert isinstance(value, str) and len(value) >= schema.get("minLength", 0), (
            where
        )


@pytest.mark.parametrize("severity", ["blocking", "minor"])
def test_lite_finding_bead_matches_kit_schema(tmp_path, severity):
    executable = shutil.which("sc-compose")
    if not executable:
        pytest.skip("sc-compose on PATH is required")
    line = next(
        line.strip()
        for line in TEMPLATE.read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("FINDING_VARS=$(")
    )
    finding = {
        "id": "p1.f1",
        "severity": severity,
        "category": "correctness",
        "refs": ["src/a.py:1", "src/b.py:2"],
        "issue": "The value is lost.\nDetail.",
        "required_correction": "Preserve the value.",
        "reviewer": "qa",
        "reviewer_display": "qa",
    }
    qa = {
        "id": "p1.s1.sprint-1-qa",
        "metadata": {
            "phase": "p1",
            "sprint": "sprint-1",
            "stack": "p1-stack",
            "difficulty": "normal",
        },
    }
    sprint = {"id": "p1.s1", "parent": "p1", "metadata": {}}
    script = "\n".join(
        [
            f"finding={json.dumps(json.dumps(finding))}",
            f"QA={json.dumps(json.dumps(qa))}",
            f"SPRINT_ROW={json.dumps(json.dumps(sprint))}",
            "SHA=0123456789abcdef0123456789abcdef01234567",
            "LAYER=1",
            line,
            'printf "%s" "$FINDING_VARS"',
        ]
    )
    variables = tmp_path / "vars.json"
    variables.write_text(
        subprocess.run(
            ["bash", "-euc", script], check=True, capture_output=True, text=True
        ).stdout
    )
    out = tmp_path / "bead.json"
    result = subprocess.run(
        [
            executable,
            "render",
            "--root",
            str(QA_KIT),
            "--file",
            "finding-bead.json.j2",
            "--var-file",
            str(variables),
            "--strict",
            "--output",
            str(out),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    bead = json.loads(out.read_text())
    schema = json.loads((BEAD_SCHEMAS / "finding-bead.schema.json").read_text())
    check(bead, schema, schema["$defs"])
    assert bead["metadata"]["severity"] == severity
    assert bead["metadata"]["requirements"] == ["NONE"]
    edges = {(d["depends_on_id"], d["type"]) for d in bead["dependencies"]}
    assert ("p1", "parent-child") in edges and (qa["id"], "discovered-from") in edges


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"severity": "high"}, "severity high is not blocking, important or minor"),
        ({"reviewer": None}, "missing reviewer"),
    ],
)
def test_invalid_finding_is_refused_with_typed_error_and_remedy(
    tmp_path, change, problem
):
    lines = [line.strip() for line in TEMPLATE.read_text(encoding="utf-8").splitlines()]
    check_lines = [
        next(line for line in lines if line.startswith("PROBLEM=$(")),
        next(line for line in lines if line.startswith('if [ -n "$PROBLEM" ]')),
    ]
    finding = {
        "id": "p1.f1",
        "severity": "minor",
        "category": "correctness",
        "refs": ["a.py:1"],
        "issue": "issue",
        "required_correction": "fix",
        "reviewer": "qa",
        "reviewer_display": "qa",
    }
    finding.update(change)
    finding = {k: v for k, v in finding.items() if v is not None}
    script = "\n".join(
        [
            f"finding={json.dumps(json.dumps(finding))}",
            "FINDINGS_FILE=findings.json",
            *check_lines,
            "echo rendered",
        ]
    )
    result = subprocess.run(
        ["bash", "-euc", script], capture_output=True, text=True, check=False
    )
    assert result.returncode == 2
    assert "rendered" not in result.stdout
    assert f"FINDING_INVALID: p1.f1: {problem}." in result.stderr
    assert (
        "Remedy: correct this finding in findings.json to match the atm_bd QA kit findings.schema.json"
        in result.stderr
    )


def test_qa_bead_templates_reference_canonical_schemas():
    for name in ("finding-bead", "qa-bead"):
        frontmatter = yaml.safe_load(
            (QA_KIT / f"{name}.json.j2").read_text().split("---", 2)[1]
        )
        schema = (QA_KIT / frontmatter["metadata"]["bead_schema"]).resolve()
        assert schema == (BEAD_SCHEMAS / f"{name}.schema.json").resolve()
        assert schema.is_file()


def test_qa_assignment_starts_task_before_review(tmp_path):
    import xml.etree.ElementTree as ET

    executable = os.environ.get("ATM_TEST_ATM") or shutil.which("atm")
    if not executable:
        pytest.skip("ATM_TEST_ATM or atm on PATH is required")
    variables = tmp_path / "qa-vars.json"
    variables.write_text(
        json.dumps(
            {
                "templates": "/wheel/templates",
                "task_id": "qa-1",
                "phase": "p",
                "profile": "atm-bd-lite",
                "repo": "a/b",
                "pr_number": 1,
                "branch": "work",
                "commit": "abc",
                "primary": "/work/project",
            }
        )
    )
    result = subprocess.run(
        [executable, "compose", "--template", str(TEMPLATE), "--vars", str(variables)],
        capture_output=True,
        text=True,
        check=True,
    )
    instructions = ET.fromstring(result.stdout).findtext("instructions")
    assert instructions is not None
    assert instructions.index("task-start.md.j2") < instructions.index(
        "Review repository"
    )
    assert "if the command fails, stop and report the error" in instructions


def test_lite_references_installed_finding_template_without_dangling_paths():
    text = TEMPLATE.read_text()
    assert '--file "$KIT/finding-bead.json.j2"' in text
    assert (QA_KIT / "finding-bead.json.j2").is_file()
    for name in ("sprint-group", "finding-group"):
        formula = (
            TEMPLATE.parent.parent / f"formulas/{name}.formula.toml.j2"
        ).read_text()
        assert ".atm/policy.toml" not in formula
    hook = (
        TEMPLATE.parent.parent.parent.parent
        / "crates/atm-bd-types/python/atm_bd/routes.py"
    ).read_text()
    assert "diagrams/task-close.yaml" not in hook
