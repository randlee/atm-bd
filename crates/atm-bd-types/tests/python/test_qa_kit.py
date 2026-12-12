"""The shared QA kit ships in atm_bd and every template renders its example vars."""

import json
import shutil
import subprocess
from pathlib import Path

import atm_bd
import pytest

KIT = Path(atm_bd.__file__).resolve().parent
QA_KIT = KIT / "qa"
BEAD_SCHEMAS = KIT / "skills" / "atm-beads" / "schemas"

TEMPLATES = {
    "finding-bead.json.j2": "finding-bead-vars.json",
    "qa-bead.json.j2": "qa-bead-vars.json",
    "qa-findings.md.j2": "qa-findings-vars.json",
}


def test_kit_schemas_parse_and_name_their_models():
    for name in ("qa-bead", "finding-bead", "findings"):
        schema_dir = QA_KIT if name == "findings" else BEAD_SCHEMAS
        schema = json.loads((schema_dir / f"{name}.schema.json").read_text())
        assert schema["type"] == "object"
        assert schema["required"]


def test_findings_example_carries_every_required_field():
    schema = json.loads((QA_KIT / "findings.schema.json").read_text())
    required = set(schema["properties"]["findings"]["items"]["required"])
    severities = set(schema["properties"]["findings"]["items"]["properties"]["severity"]["enum"])
    example = json.loads((QA_KIT / "examples/qa-findings-vars.json").read_text())
    assert example["findings"]
    for finding in example["findings"]:
        assert required <= finding.keys()
        assert finding["severity"] in severities


@pytest.mark.parametrize("template", sorted(TEMPLATES))
def test_kit_template_renders_its_example(tmp_path, template):
    executable = shutil.which("sc-compose")
    if not executable:
        pytest.skip("sc-compose on PATH is required")
    out = tmp_path / "out"
    result = subprocess.run(
        [
            executable,
            "render",
            "--root",
            str(QA_KIT),
            "--file",
            template,
            "--var-file",
            str(QA_KIT / "examples" / TEMPLATES[template]),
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
    text = out.read_text()
    assert "ERROR:" not in text
    if template.endswith(".json.j2"):
        bead = json.loads(text)
        schema = json.loads((BEAD_SCHEMAS / template.replace(".json.j2", ".schema.json")).read_text())
        assert set(schema["required"]) <= bead.keys()
