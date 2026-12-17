# Phase d intent

Goal (Rand 16 Dec): Pydantic is the validation layer for verify/pour, TemplateVars at the hook, and the profile compiler, with the same models in all three; JSON schemas are generated from those models (one source); Rust-owned types (HookRequest, PhaseConfig) are not duplicated. Each stage's bead carries only the fields that stage needs. Release 0.25.38.

## Deliverables
Priority order (Rand 16 Dec: the items discussed with arch-hex first): d-1, d-3, d-5, d-4, then d-2.

- **d-1** ANC-014: port orchestration's Pydantic bead models as they are first; verify and pour validate every bead with them; atm-beads/schemas are generated from them and stay byte-identical with hexide-bd's; check_model's required-field loop is deleted.
- **d-2** Lite's formulas stop writing metadata that nothing reads at that stage ("I do not want fields that are not necessary for a bd at a particular stage"). Required-only schemas for triage, review, audit and land are proposed to Rand and hexide-bd before they are added.
- **d-3** atm-bd#450: `TemplateVars` (optional `SelfCertify`) is a Pydantic model checked at the hook level (Rand 16 Dec: "yes pydantic checks at the hook level for template vars"); adds pydantic>=2 to the wheel. atm-bd#449 `HookRequest.assignee_team()`.
- **d-3 (cont.)** `same_agent` moved into atm-bd (Rand 16 Dec: "I would like same_agent logic moved to atm-bd ... add to his line cap"), from hexide-bd#311's design and name table; atm-bd's own assignee compares use it; its lines are added to the cap.
- **d-4** The profile compiler validates templates' declared vars against TemplateVars and parses phase/profile files and hook-spec YAML into their models before a phase starts. An unreadable or malformed phase file fails both `atm-bd verify` and validate-plan with a typed error naming the file and the parse error (Rand 16 Dec).
- **d-5** atm-bd dispatches task.close to a profile-registered branch per bead stage, each with its own Pydantic model (Rand 16 Dec); default keeps today's single entry point.

## Out of scope
Editing the shared schemas without hexide-bd's agreement; #398, #434, #438, #439; session-start hooks.

## Budget
Production .py (non-comment) at or under the cap in effect after #447 lands; d-1 deletes check_model code it replaces. Any raise is reported with its count before merge.
