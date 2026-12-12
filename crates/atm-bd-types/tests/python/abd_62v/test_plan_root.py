"""The plan root carries the integration branch validate-plan reads the plan from; it is never guessed."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[3] / "python/atm_bd/skills/atm-beads"


def render(values: dict) -> subprocess.CompletedProcess:
    return render_template(SKILL / "templates/plan-root.json.j2", values)


def render_template(template: Path, values: dict) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as scratch:
        variables = Path(scratch) / "vars.json"
        variables.write_text(json.dumps(values))
        return subprocess.run(
            [
                "sc-compose",
                "render",
                "--strict",
                "--root",
                str(template.parent),
                "--file",
                str(template),
                "--var-file",
                str(variables),
            ],
            capture_output=True,
            text=True,
            check=False,
        )


class PlanRootTests(unittest.TestCase):
    def setUp(self):
        self.values = json.loads((SKILL / "examples/plan-root-vars.json").read_text())

    def test_integration_branch_is_rendered_as_given(self):
        result = render({**self.values, "integration_branch": "release/phase-d"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["metadata"]["integration_branch"], "release/phase-d")

    def test_integration_branch_is_required(self):
        result = render({k: v for k, v in self.values.items() if k != "integration_branch"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("integration_branch", result.stderr)

    def test_stack_bead_uses_root_values(self):
        template = SKILL / "templates/stack-bead.json.j2"
        result = render_template(
            template, {**self.values, "id": "atm-phase-bj", "phase": "bj", "integration_branch": "integrate/phase-bj"}
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        bead = json.loads(result.stdout)
        self.assertEqual(bead["id"], "atm-phase-bj.stack")
        self.assertEqual(bead["dependencies"][0]["depends_on_id"], "atm-phase-bj")
        self.assertEqual(
            bead["metadata"], {"phase": "bj", "trunk": "integrate/phase-bj", "stack_number": None, "layers": []}
        )


if __name__ == "__main__":
    unittest.main()
