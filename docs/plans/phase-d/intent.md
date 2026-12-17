# Phase d intent

Goal (Rand 16-17 Dec): Pydantic is the one validation layer; atm-bd owns one hook router that matches (hook, type), validates with the row's Pydantic model and calls the row's script ("zero duplicate code"); each profile owns only its [[routes]] table, models and scripts. Bead ids carry the phase. Release 0.25.38.

Design: ~/.config/atm/share/atm-bd/phase-d-hook-router-design.md, signed off by Rand 17 Dec for sections 1-6, 8 (8a-8d) and 10. Edge cases E1 (template phase differs from bead id phase) and E2 (untyped refusal false blocks) are studied in a later phase; no extra refusals now.

## Deliverables
- **d-1 validation-models (contract)**: pydantic>=2; orchestration's bead models copied verbatim, then trimmed of what neither lite nor hexide uses (hexide agreed); line_budget required on dev/fix (harmonized with hexide); phase-prefixed child ids; Rust Route in Profile; PhaseVars and the run(req, vars, beads) script contract; schemas exported from the models; ADR-ABD-0009, REQ-ABD-0083.
- **d-2 verify-models**: verify and validate-plan validate with the models; duplicated shape checks deleted; phase file through phase.load; mis-prefixed ids warn in verify and are refused by validate-plan; queues lists real skip errors for every profile.
- **d-3 lite-routes**: lite's hooks become [[routes]] rows plus scripts with no routing, gate, bd read or validation of their own; per-type lite models; templates render phase; task-start template; refused/cancelled closes typed; launcher stubs, STAGES/match and queue_warnings deleted; specs match (hook-strategy rows 9, 13, 14, 19).
- **d-5 same-agent**: same_agent in Rust (hexide-bd#311), assignee_team (#449), outcome (#454); atm-bd's compares switched; no CAPACITY_EXCEEDED skip entry.
- **d-6 stage-fields**: lite formulas write only fields their stage needs, line_budget on dev/fix, phase-prefixed ids.
- **d-7 prerelease-tag**: the bump edits only our versions.
- **d-8 hook-router**: atm_bd/routes.py and one router module registered once per repo; phase and type from the template; one bd read plus declared refs; untyped call on a running phase's id refused "use the template"; compile checks over [[routes]] replace the NO-HANDLER scan (absorbs former d-4); router diagram and spec; REQ-ABD-0084 supersedes REQ-ABD-0009.

- **d-9 lite-integration**: lite runs through the router end to end; lite's launchers and queue_warnings deleted; cron_collect uses same_agent; line ratchet after a dead-code sweep.

Waves: wave 1 d-1, d-5, d-7; wave 2 d-2, d-6, d-8, d-3; wave 3 d-9 (integration). Critical path 3, sprint count 8. Architect decisions from plan-hardening are in the abd-phase-d design.

hexide-bd adopts the router in its own wave 3 after d-8 (arch-hex).

## Out of scope
#398 per-skill requires.toml (open PR, stalled on its overage; carried unless Rand adds it); #434, #438, #439; session-start hooks; E1 and E2.

## Budget
Per sprint `line_budget` (production lines, tests and comment-only lines exempt), from hexide-bd-reviewer's aggressive review, 17 Dec; QA checks each PR's measured change against its bead.

| d-1 | d-2 | d-3 | d-5 | d-6 | d-7 | d-8 | d-9 | Phase |
|---|---|---|---|---|---|---|---|---|
| +190 | -21 | +90 | -1 | 0 | 0 | +95 | -320 | **+33** |

Reconciliation with the signed design is in the abd-phase-d design.

hexide-bd, after adopting: about -108, or -170 with its launcher.

## Locked anchors
ANC-014 (d-1 copies first), ANC-015 (new records), ANC-004/006 and ANC-011 (d-2), ANC-001/003/005 (d-3, d-8), ANC-008 (d-5), ANC-012 (d-1).
