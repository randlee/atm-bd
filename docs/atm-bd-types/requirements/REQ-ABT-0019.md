# Requirement: Bead not closed refusal

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-01  
**Owner:** Rand Lee  

---

## REQ-ABT-0019: Bead not closed refusal

**Status:** Draft  

### Requirement Statement

Definitions: The task's bead is the bead whose id is the task id. A bead is not closed when its status is any status other than closed, such as in progress, blocked or deferred. BEAD_NOT_CLOSED is an error identifier, as REQ-ABT-0006 defines that term. A Fix and the fix function are as REQ-ABT-0006 defines them.

**MUST statements:**

- When the task's bead is not closed, the task-close hook MUST refuse the task close with the error identifier BEAD_NOT_CLOSED.
- For the hook task.close and the error identifier BEAD_NOT_CLOSED, the fix function of REQ-ABT-0006 MUST return a Fix.

### Rationale

The name BEAD_NOT_CLOSED covers every status other than closed; a name such as BEAD_OPEN would miss a bead that is in progress, blocked or deferred.

### Success Criteria

**Acceptance Criteria:**

- [ ] Close a task whose bead is in progress, blocked or deferred and verify the task-close hook returns refused with the error identifier BEAD_NOT_CLOSED.
- [ ] Call the fix function with task.close and BEAD_NOT_CLOSED and verify it returns a Fix.

### Dependencies

**Requires:**

- REQ-ABT-0006

### Implementation Notes

Source: ab-lead step 3 rulings (ab-lead-step3-rulings.md), section "The two ErrorIds hex-lead asked for", items 1 and 2. BEAD_NOT_CLOSED is not yet an ErrorId variant in crates/atm-bd-types/src/hook.rs.