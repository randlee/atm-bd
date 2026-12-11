# Requirement: A refused or cancelled close returns the bead first

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABL-0037: A refused or cancelled close returns the bead first

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When the closing agent holds the claim on the bead of a refused or cancelled close, the close hook MUST answer refused with BEAD_STILL_CLAIMED.
- Unless the closing agent holds the claim on the bead of a refused or cancelled close, the close hook MUST answer with the close-and-trigger answer.

### Rationale

An agent that gives a task back must first return its bead, or the bead stays claimed and no one else can be assigned it. Any other state is outside the closing agent's control, so refusing it would only stall the close.

### Success Criteria

**Acceptance Criteria:**

- [ ] A refused close by agent a1 of a bead in_progress and assigned to a1 is refused with BEAD_STILL_CLAIMED, and the refusal's message tells a1 to run `bd update <bead> --status open`.
- [ ] A cancelled close by agent a1 of a bead hooked and assigned to a1 is refused with BEAD_STILL_CLAIMED.
- [ ] A cancelled close by agent a1 of an open bead, or of a bead assigned to a2, gets a handled answer with the task.close action and then the cron.trigger action.

### Dependencies

**Related:**

- REQ-ABD-0016
- REQ-ABD-0017

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026, relayed by arch-ai: records describe the one implementation that compiles; the close-hook rules of the deprecated shared records are rehomed only where lite's own task.close hook implements them. Rehomed from REQ-ABD-0016 and REQ-ABD-0017 (first statements). Implemented at plugins/atm-bd-lite/scripts/atm-bd-task-hook-impl.py:52-61; the fix text `bd update <bead> --status open` is the atm-bd-types error table row at crates/atm-bd-types/src/hook.rs:223.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003