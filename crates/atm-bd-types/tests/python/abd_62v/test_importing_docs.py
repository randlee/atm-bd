import unittest
from pathlib import Path


class ImportingDocsTests(unittest.TestCase):
    def test_planning_documents_sprint_id_rule_and_export_remedy(self):
        skill_dir = Path(__file__).resolve().parents[3] / "python/atm_bd/skills/atm-beads"
        planning = (skill_dir / "resources/planning.md").read_text()
        self.assertIn("`<prefix>-<sprint>`", planning)
        self.assertIn("metadata (for example, root `acme-phase-d`", planning)
        self.assertIn("container IDs must match the console's <prefix>-<sprint> convention", planning)
        self.assertIn("`bd rename <old-id> <prefix>-<sprint>`", planning)
        self.assertIn("updates references and", planning)

    def test_phase_index_instruction_is_an_import_procedure_step(self):
        skill_dir = Path(__file__).resolve().parents[3] / "python/atm_bd/skills/atm-beads"
        procedure = (skill_dir / "resources/importing-md-plan.md").read_text()
        skill = (skill_dir / "SKILL.md").read_text()
        # Copy justification: importing-md-plan.md source lines 51 and 82;
        # planning.md source line 28; SKILL.md source lines 75 and 87.
        self.assertIn("9. **Export and verify**", procedure)
        self.assertIn("follow the selected profile", procedure)
        self.assertIn("atm-bd plan-export --phase <x>", procedure)
        self.assertIn("atm-bd verify --phase <x>", procedure)
        self.assertLess(procedure.index("atm-bd plan-export --phase <x>"), procedure.index("atm-bd verify --phase <x>"))
        self.assertIn("commit the exported index, DAG and phase", procedure)
        self.assertNotIn("never commits or pushes) without", skill)
        planning = (skill_dir / "resources/planning.md").read_text()
        for doc in (" ".join(procedure.split()), " ".join(planning.split())):
            self.assertIn("atm-bd plan-export --phase <x>", doc)
            self.assertIn("atm-bd verify --phase <x>", doc)
            self.assertIn("integration branch", doc)
        self.assertNotIn("After importing a phase plan, export the sprint index", skill)


if __name__ == "__main__":
    unittest.main()
