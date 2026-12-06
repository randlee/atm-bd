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

**MUST statements:**

- When the task id is not a bead in the bead database of its working directory, the close hook MUST return not-applicable.
- When a read failure occurs, the close hook MUST return a read refusal.

### Rationale

Not-applicable is reserved for tasks that are not beads of this repository and for phases with no phase file here (REQ-ABL-0020); every other read failure is reported to the caller as refused so the failed read is visible.

### Success Criteria

**Acceptance Criteria:**

- [ ] Close a task whose id is not a bead in the repository's bead database, including a bead of another repository, and verify the close hook returns not-applicable.
- [ ] Make a bead read fail for a task whose id is a bead id and verify the close hook returns refused, naming the bead read.
- [ ] With a phase file that exists but cannot be parsed, verify the close hook returns refused, naming the phase-file read.

### Implementation Notes

Source: arch-ai ruling, relayed by ab-lead in task-ab-quality-close-hook-records.md. Anchor: none. Amended 2026-12-02 by ab-lead ruling (bead abd-vjw), citing Rand on 1 Dec: "if the bead is not recognized as part of the stage, blocking close is not allowed". A missing phase file is not-applicable (REQ-ABL-0020), not a read failure.
