# Phase d intent

Goal (Rand 16 Dec): Pydantic is the one validation layer, with the same models in verify/pour, at the hook (TemplateVars) and in the compiler; JSON schemas are generated from those models; Rust-owned types (HookRequest, PhaseConfig) are not duplicated. atm-bd-lite's hooks follow the hook strategy arch-hex reviewed. Each stage's bead carries only the fields that stage needs. Release 0.25.38.

Priority (Rand 16 Dec): the items Rand discussed with arch-hex come first.

## Deliverables
- **d-1 validation-models (contract)**: pydantic>=2 in the wheel; orchestration's Pydantic bead models ported as they are first (ANC-014), minus its CLI, load_phase and the type-guard helpers nothing else calls; TemplateVars with optional SelfCertify {bead, bd_state closed|claimed, commit 40-hex, pr, reason, at} (#450); CloseBranch; schemas exported from the models with the port's own export loop, byte-identical with hexide-bd's; ADR-ABD-0009, REQ-ABD-0083 (renumbered if #398 lands first). Harmonized line limit: the shared dev and fix models require `line_budget` (int), as hexide-bd already does (#278), and the sprint model carries the sprint's total.
- **d-2 verify-models**: verify and validate-plan validate every bead with the models; plan_checks keeps only graph and phase-file cross-checks (root, phase match, unknown blocker, cycle, trunk/branch, reviewers on the roster) and deletes the shape checks the models make; an unreadable or malformed phase file fails both through the existing phase.load refusal; atm-bd queues lists the cron's real assignment skip errors for every profile, moving lite's skip listing into the core.
- **d-3 lite-hook-strategy** (Rand 20:37 PT: approved), by row of arch-hex's review (~/.config/atm/share/hexide-bd/atm-bd-hooks-vs-hexide-strategy.md):
  - 1, 2, 15: profile-first gate in start, assign, close and the launcher.
  - 3, 4, 5, 6: untyped request, unparseable envelope, missing bead, no outcome are not-applicable.
  - 7: same_agent (from d-5) in lite's start and close compares.
  - 8: BEAD_NOT_CLOSED only for the bead's owner.
  - 9: no stderr duplicate of a refusal.
  - 10: one bd show per call; the triage children read only with a diagram edge.
  - 11: one bd deadline per hook call.
  - 12: assign gets its own file and a shared helper; each close stage its own file or diagram.
  - 13: yaml specs for start, assign and cron; task-close.yaml fixed to profile-first and to match the code.
  - 14: self_certify after ATM_HOOK_TIMEOUT (with #450).
  - 19: cron.yaml covers the nag / task-list branch.
  - Also: TemplateVars validated at the close hook; lite's queue_warnings deleted.
  - Rows 16 (already matches), 20 (kept), 17 and 18 (hexide-side) need nothing in atm-bd.
- **d-4 compiler-models**: the compiler validates templates' declared vars against TemplateVars with the d-1 models and its existing finding type (profile-file and hook-spec models only if d-1 defines them).
- **d-5 same-agent**: same_agent in Rust with binding and .pyi (hexide-bd#311 design, 8-row table as tests); HookRequest.assignee_team() (#449) and HookRequest.outcome() in the binding (#454); atm-bd's own assignee compares use same_agent; the cron keeps its capacity check but no longer records a CAPACITY_EXCEEDED skip entry.
- **d-6 stage-fields**: lite's formulas write `line_budget` on every dev and fix bead and QA checks the PR against it; and they stop writing fields nothing reads at that stage. Blocked: the ported models require checked_title, lint_command, phase_feature and policy_path and expect a sanity stage lite lacks; Rand chooses (a) drop only filed_by and plan_scope, (b) per-profile model selection, or (c) hexide agrees to make them optional.
- **d-7 prerelease-tag** (Rand 20:37 PT: approved): scripts/prerelease_tag.py edits only atm-bd-types' version entry in Cargo.lock (no generate-lockfile) and also bumps lite SKILL.md and uv.lock.
- **d-9 repo-reviewer** (Rand 16 Dec: approved): hexide-bd-reviewer copied byte-identical as an optional repo agent in .claude/agents/, with .sc/hexide/context.md; atm-bd's repo role extensions (quality-mgr, architect) run it on PR diffs and sprint beads when the file exists. Repo files only; the kit and lite are unchanged.

Waves: d-1, d-5, d-7, d-9 first; then d-2, d-4, d-6 after d-1, and d-3 after d-1 and d-5. Critical path 2, sprint count 8.

## Proposed, not approved
- d-8 close-branches: per-stage task.close dispatch via a new CoreProfile.close_branches(); reverses REQ-ABD-0009's 12-10 deprecation. Rand asked for an explanation.

## Out of scope
Changing the shared models without hexide-bd's agreement; #398 per-skill requires.toml (open PR, stalled on its line overage; carried unless Rand adds it); #434, #438, #439; session-start hooks.

## Budget
Per sprint, set from hexide-bd-reviewer's review of develop 48a217ef (16 Dec), each sprint's `line_budget` on its bead; QA checks the PR's measured production-line change against it.

| Sprint | line_budget | Basis |
|---|---|---|
| d-1 | +265 | copied port about 240 after dropping main, load_phase and unused type guards; TemplateVars+SelfCertify about 15; CloseBranch about 6; export loop reused about 5 |
| d-2 | -27 | deletes duplicated shape, ledger and reviewer checks (-33) and the queues getattr (-4); calls phase.load and moves the skip listing (+10) |
| d-3 | +80 | assign file and shared helper, one deadline, profile-first launcher, self_certify and vars check; minus queue_warnings (-13) |
| d-4 | +20 | TemplateVars check in the compiler reusing its finding type |
| d-5 | -1 | bindings and stubs about +5; replaced compares and the capacity entry about -6 (Rust not counted) |
| d-6 | 0 | formula data only |
| d-7 | 0 | repo-only script, outside the counted roots |
| d-9 | 0 | repo agent and role files, outside the counted roots |
| **Phase** | **+337** | cap 7288 -> about 7625, moved by each sprint's measured change, not set ahead |

Comment-only lines and tests are exempt.

## Locked anchors
ANC-014 (d-1), ANC-015 (all new records), ANC-004/006 (d-2), ANC-011 (d-2), ANC-001/003/005 (d-3), ANC-008 (d-3, d-5), ANC-012 (d-1 ports validation models only). Mapping in abd-phase-d design.
