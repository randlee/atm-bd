# Requirement: A completed close needs the bead closed

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABL-0036: A completed close needs the bead closed

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When a completed close passes its stage check and the bead of the task close is not closed and is not a held triage parent, the close hook MUST answer refused with BEAD_NOT_CLOSED.
- When a completed close passes its stage check and the bead of the task close is closed, the close hook MUST answer with the close-and-trigger answer.

### Rationale

The agent closes its bead before it closes its task, so a task close whose bead is still open is refused with the fix to close the bead first. An accepted close triggers the phase's cron at once, so the next assignment does not wait for the next tick.

### Success Criteria

**Acceptance Criteria:**

- [ ] A completed close of a stage:review bead whose bd status is open is refused with BEAD_NOT_CLOSED.
- [ ] A completed close of a stage:dev bead with a valid close sha and bd status closed gets a handled answer whose actions are the task.close action and then the cron.trigger action of the bead's phase.
- [ ] A completed close of a stage:dev bead with an invalid close sha and bd status open is refused with FIX_EVIDENCE, not BEAD_NOT_CLOSED.

### Dependencies

**Related:**

- REQ-ABL-0033
- REQ-ABL-0035
- REQ-ABL-0017
- REQ-ABD-0010
- REQ-ABD-0013
- REQ-ABD-0015

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026, relayed by arch-ai: records describe the one implementation that compiles; the close-hook rules of the deprecated shared records are rehomed only where lite's own task.close hook implements them. Rehomed from REQ-ABD-0013 and REQ-ABD-0015 (first statement) and the check order of REQ-ABD-0010. Implemented at plugins/atm-bd-lite/scripts/atm-bd-task-hook-impl.py:48-51 (the two actions), plugins/atm-bd-lite/scripts/atm-bd-task-hook-impl.py:64-97 (stage checks), plugins/atm-bd-lite/scripts/atm-bd-task-hook-impl.py:98-117 (held triage parent), plugins/atm-bd-lite/scripts/atm-bd-task-hook-impl.py:118-120 (closed check, then handled).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003