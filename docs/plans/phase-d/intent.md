# Phase d intent

Goal (Rand 16 Dec): `atm-bd verify` checks that every bead is well formed, using the shared per-stage bead schemas in `atm-beads/schemas/` (byte-identical with hexide-bd), and each stage's bead carries only the fields that stage needs. Release 0.25.37.

## Deliverables
- **d-1** `verify` validates every phase bead against its stage's schema, live and in `--plan` mode, with a small validator for the keywords the schemas use (no new package dependency). check_model's per-container required-field loop is deleted.
- **d-2** Lite's formulas stop writing metadata that nothing reads at that stage ("I do not want fields that are not necessary for a bd at a particular stage"). Required-only schemas for triage, review, audit and land are proposed to Rand and hexide-bd before they are added.
- **d-3** atm-bd#450: `TemplateVars` (optional `SelfCertify`) is a Pydantic model checked at the hook level (Rand 16 Dec: "yes pydantic checks at the hook level for template vars"); adds pydantic>=2 to the wheel. atm-bd#449 `HookRequest.assignee_team()`.
- **d-3 (cont.)** `same_agent` moved into atm-bd (Rand 16 Dec: "I would like same_agent logic moved to atm-bd ... add to his line cap"), from hexide-bd#311's design and name table; atm-bd's own assignee compares use it; its lines are added to the cap.

## Out of scope
Editing the shared schemas without hexide-bd's agreement; porting orchestration's bead_schema.py (ANC-014's "unchanged" port is replaced by the shared schemas); #398, #434, #438, #439; session-start hooks.

## Budget
Production .py (non-comment) at or under the cap in effect after #447 lands; d-1 deletes check_model code it replaces. Any raise is reported with its count before merge.
