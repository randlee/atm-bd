# Requirement: Close hook applies only to lite-stage beads of a lite phase

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-01  
**Owner:** Rand Lee  

---

## REQ-ABL-0013: Close hook applies only to lite-stage beads of a lite phase

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- The close hook MUST answer not-applicable for a task close whose bead has no lite stage.
- The close hook MUST answer not-applicable for a task close whose bead does not belong to a lite phase.

### Rationale

A bead outside atm-bd-lite's stages or phase is another hook's work; answering not-applicable lets that hook decide and never blocks the close. Ownership uses the parent-chain walk (REQ-ABL-0003, REQ-ABL-0007). Two phases with different profiles may run in parallel with the same agents, so the owning phase is decided from the bead, never from the closing agent or its session (REQ-ABL-0003).

### Success Criteria

**Acceptance Criteria:**

- [ ] Closing a task whose bead has no `stage:` label yields not-applicable from the close hook.
- [ ] Closing a task whose bead's `stage:` label is `stack` yields not-applicable from the close hook.
- [ ] Closing a task whose bead has `stage:dev` but whose parent chain does not reach the root of a lite phase yields not-applicable from the close hook.
- [ ] With a lite phase and a phase of another profile running in parallel with the same agents, closing a task whose bead has `stage:dev` and whose parent chain reaches the other phase's root yields not-applicable from the close hook, whichever agent or session closes it.

### Dependencies

**Related:**

- REQ-ABL-0003
- REQ-ABL-0004
- REQ-ABL-0007

### Implementation Notes

Source: owner ruling (Rand), relayed by the coordinator on 2026-12-01 for docs/abl-close-rand-rules. Replaces the former refusal of a completed close with an unknown or missing stage.