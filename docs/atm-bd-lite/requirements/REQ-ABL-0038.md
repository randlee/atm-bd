# Requirement: The close hook assigns no bead and changes no bead

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABL-0038: The close hook assigns no bead and changes no bead

**Status:** Draft  

### Requirement Statement

**MUST NOT statements:**

- The close hook MUST NOT return a task.assign action.
- The close hook MUST NOT run a bd command other than `bd show` and `bd list`.

### Rationale

Assignment belongs to the phase's cron, which the close-and-trigger answer starts at once; an assignment inside the hook would duplicate the cron's work within the hook's time limit. Reading only keeps the bead's assignee as the closing agent left it.

### Success Criteria

**Acceptance Criteria:**

- [ ] For every answer of the close hook in its tests, no action has command task.assign.
- [ ] With bd on PATH replaced by a wrapper that logs its calls, every close hook test logs only `bd show` and `bd list` calls.

### Dependencies

**Related:**

- REQ-ABL-0033
- REQ-ABD-0015
- REQ-ABD-0017

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026, relayed by arch-ai: records describe the one implementation that compiles; the close-hook rules of the deprecated shared records are rehomed only where lite's own task.close hook implements them. Rehomed from the MUST NOT statements of REQ-ABD-0015 and REQ-ABD-0017. Implemented at plugins/atm-bd-lite/scripts/atm-bd-task-hook-impl.py:48-51 (the only actions: close_original and cron_trigger) and plugins/atm-bd-lite/scripts/atm-bd-task-hook-impl.py:40, 82, 92, 104-115 (the only bd calls: show and list).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003