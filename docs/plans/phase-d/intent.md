# Phase d intent

Goal (Rand 16 Dec): Pydantic is the one validation layer, with the same models in verify/pour, at the hook (TemplateVars) and in the compiler; JSON schemas are generated from those models; Rust-owned types (HookRequest, PhaseConfig) are not duplicated. Each stage's bead carries only the fields that stage needs. Release 0.25.38.

Priority (Rand 16 Dec): the items Rand discussed with arch-hex come first.

## Deliverables
- **d-1 validation-models (contract)**: pydantic>=2 in the wheel; orchestration's Pydantic bead models ported as they are first (ANC-014); TemplateVars with optional SelfCertify (#450); CloseBranch; schemas regenerated from the models, byte-identical with hexide-bd's; ADR-ABD-0009 and REQ-ABD-0083; the phase's line cap.
- **d-2 verify-models**: verify and validate-plan validate every bead with the models; check_model's field loop deleted; an unreadable or malformed phase file fails both with a typed error naming the file and the parse error; atm-bd queues lists the cron's real assignment skip errors for every profile.
- **d-3 close-branches**: atm-bd dispatches task.close to a profile-registered branch per bead stage, each validating its own TemplateVars model; default keeps today's single profile hook.
- **d-4 compiler-models**: the compiler validates template vars, profile files and hook specs with the same models.
- **d-5 same-agent**: same_agent in Rust with binding (hexide-bd#311 design and name table), HookRequest.assignee_team() (#449); atm-bd's own assignee compares use it; the cron stops recording CAPACITY_EXCEEDED (an agent at capacity is normal).
- **d-6 stage-fields**: lite's formulas stop writing fields nothing reads at that stage.

Waves: d-1 and d-5 first; then d-2, d-3, d-4, d-6 in parallel. Critical path 2, sprint count 6.

## Out of scope
Changing the shared models without hexide-bd's agreement; #398 (carried to the next phase); #434, #438, #439; session-start hooks.

## Budget
One cap for the phase, set in d-1, signed by Rand at plan review (estimate about +545 production lines over 7288). Comment-only lines and tests are exempt.

## Locked anchors
ANC-014 (d-1), ANC-015 (all new records), ANC-004/006 (d-2), ANC-011 (d-2), ANC-001/003/005 (d-3), ANC-008 (d-5), ANC-012 (d-1 ports validation models only). Mapping in abd-phase-d design.
