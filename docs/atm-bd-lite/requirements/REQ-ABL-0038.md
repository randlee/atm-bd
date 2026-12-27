# Requirement: The close hook assigns no bead and reads beads only through scoped, bounded bd queries

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABL-0038: The close hook assigns no bead and reads beads only through scoped, bounded bd queries

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Every bd query of the close hook, other than a `bd show` of one bead, MUST run through the bd collector.
- Every bd query of the close hook MUST carry a phase filter or a bead filter.
- Every bd call of the close hook MUST be given a time limit that ends no later than the close hook deadline.

**MUST NOT statements:**

- The close hook MUST NOT return a task.assign action.

### Rationale

Assignment belongs to the phase's cron, which the close-and-trigger answer starts at once; an assignment inside the hook would duplicate the cron's work within the hook's time limit. Reading only keeps the bead's assignee as the closing agent left it. Phase bead reads go through the bd collector (REQ-ABD-0097) so the phase's cache file stays current, carry a phase or bead filter (REQ-ABD-0099) because an unfiltered read of the beads database is too slow for a hook, and end by the hook's deadline (REQ-ABD-0094) so the hook answers in time; a single-bead `bd show` stays allowed. Owner-approved change of Rand Lee, 22 Dec 2026.

### Success Criteria

**Acceptance Criteria:**

- [ ] For every answer of the close hook in its tests, no action has command task.assign.
- [ ] Search the close hook's code and observe that every bd command that reads beads, other than a `bd show` of one bead, is issued from `python/atm_bd/collectors/bd.py`.
- [ ] With bd on PATH replaced by a wrapper that logs its calls, every bd call logged by a close hook test carries a `-l phase-<x>` option or a bead id.
- [ ] With a fake bd runner and a controlled clock, every bd call of the close hook receives a time limit ending no later than the close hook deadline.

### Dependencies

**Related:**

- REQ-ABL-0033
- REQ-ABD-0015
- REQ-ABD-0017
- REQ-ABD-0094
- REQ-ABD-0097
- REQ-ABD-0099

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026, relayed by arch-ai: records describe the one implementation that compiles; the close-hook rules of the deprecated shared records are rehomed only where lite's own task.close hook implements them. Rehomed from the MUST NOT statements of REQ-ABD-0015 and REQ-ABD-0017. Implemented at plugins/atm-bd-lite/scripts/atm-bd-task-hook-impl.py:48-51 (the only actions: close_original and cron_trigger) and plugins/atm-bd-lite/scripts/atm-bd-task-hook-impl.py:40, 82, 92, 104-115 (the bd calls; the 22 Dec 2026 change routes phase bead reads through the bd collector).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003