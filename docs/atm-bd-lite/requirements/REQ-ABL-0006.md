# Requirement: Close hook read failure handling

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABL-0006: Close hook read failure handling

**Status:** Draft  

### Requirement Statement

Definitions: A bead read is the close hook's read of the bead whose id is the task id. A phase-file read is the close hook's read of the task's phase file. A read failure is a bead read that fails for a reason other than the task id not being a bead id, or a phase-file read that fails. A read refusal is a refused answer that names the failed read.

**MUST statements:**

- When the task id is not a bead id, the close hook MUST return not-applicable.
- When a read failure occurs, the close hook MUST return a read refusal.

### Rationale

Not-applicable is reserved for tasks that are not beads; every other read failure is reported to the caller as refused so the failed read is visible.

### Success Criteria

**Acceptance Criteria:**

- [ ] Close a task whose id is not a bead id and verify the close hook returns not-applicable.
- [ ] Make a bead read fail for a task whose id is a bead id and verify the close hook returns refused, naming the bead read.
- [ ] Make a phase-file read fail and verify the close hook returns refused, naming the phase-file read.

### Implementation Notes

Source: arch-ai ruling, relayed by ab-lead in task-ab-quality-close-hook-records.md. Anchor: none.