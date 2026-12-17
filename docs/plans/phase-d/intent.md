# Phase d intent

Goal (Rand 16 Dec): Pydantic is the one validation layer, with the same models in verify/pour, at the hook (TemplateVars) and in the compiler; JSON schemas are generated from those models; Rust-owned types (HookRequest, PhaseConfig) are not duplicated. Each stage's bead carries only the fields that stage needs. Release 0.25.38.

Priority (Rand 16 Dec): the items Rand discussed with arch-hex come first.

## Deliverables
- **d-1 validation-models (contract)**: pydantic>=2 in the wheel; orchestration's Pydantic bead models ported as they are first (ANC-014); TemplateVars with optional SelfCertify {bead, bd_state closed|claimed, commit 40-hex, pr, reason, at} (#450); CloseBranch; schemas regenerated from the models, byte-identical with hexide-bd's; ADR-ABD-0009 and REQ-ABD-0083; the phase's line cap.
- **d-2 verify-models**: verify and validate-plan validate every bead with the models; check_model's field loop deleted; an unreadable or malformed phase file fails both with a typed error naming the file and the parse error; atm-bd queues lists the cron's real assignment skip errors for every profile.
- **d-3 hook-template-vars**: the lite task-close hook validates template vars (TemplateVars with SelfCertify) at the hook; lite's queue_warnings deleted. Proposed expansion for Rand: lite hooks follow the hexide hook strategy (arch-hex's 14 rows).
- **d-4 compiler-models**: the compiler validates template vars, profile files and hook specs with the same models.
- **d-5 same-agent**: same_agent in Rust with binding (hexide-bd#311 design and name table), HookRequest.assignee_team() (#449) and HookRequest.outcome() in the binding (#454); atm-bd's own assignee compares use it; the cron stops recording CAPACITY_EXCEEDED (an agent at capacity is normal).
- **d-6 stage-fields**: lite's formulas stop writing fields nothing reads at that stage.

Waves: d-1 and d-5 first; then d-2, d-3, d-4, d-6 in parallel. Critical path 2, sprint count 6.

## Proposed, for Rand's decision
- d-8 close-branches: per-stage task.close dispatch via a new CoreProfile.close_branches() (reverses REQ-ABD-0009's 12-10 deprecation); not required by the phase.
- d-3 expansion: atm-bd-lite hooks follow the hexide hook strategy.
- d-7 prerelease-tag: prerelease_tag.py edits only atm-bd-types' lock entry and bumps lite SKILL.md and uv.lock.

## Out of scope
Changing the shared models without hexide-bd's agreement; #398 (carried to the next phase); #434, #438, #439; session-start hooks.

## Budget
Dead code is deleted before the raise (rule: delete dead code before any budget raise). A name-reference sweep of every production function and class on develop (16 Dec) found no unreferenced code; the deletions below are the code this phase makes dead, each in the sprint that owns its file:

| Deletion | Sprint | Lines |
|---|---|---|
| plan_checks.check_model per-container field loop (plan_checks.py:51-65), replaced by the bead models | d-2 | -15 |
| cli.queues `getattr(profile, "queue_warnings")` block (cli.py:282-285), replaced by the core skip list for every profile | d-2 | -4 |
| atm_bd_lite.PhaseProfile.queue_warnings (atm_bd_lite/__init__.py), dead once queues reads skips in the core | d-3 | -13 |
| cron_collect CAPACITY_EXCEEDED skip entry (cron_collect.py:190-192), check kept | d-5 | -2 |
| **Total deleted** | | **-34** |

Additions (estimates): d-1 about +420 (models port about 360, TemplateVars/CloseBranch about 40, schema generator about 20), d-2 about +20, d-3 about +70, d-4 about +50, d-5 about +15 Python. Gross about +575; **net of deletions about +541 over 7288, so a cap of about 7829**, set once in d-1 and signed by Rand at plan review. Comment-only lines and tests are exempt.

## Locked anchors
ANC-014 (d-1), ANC-015 (all new records), ANC-004/006 (d-2), ANC-011 (d-2), ANC-001/003/005 (d-3), ANC-008 (d-5), ANC-012 (d-1 ports validation models only). Mapping in abd-phase-d design.
