# Requirement: Hook refusal fix lookup

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABT-0006: Hook refusal fix lookup

**Status:** Draft  

### Requirement Statement

Definitions: A hook identifies task.assign, task.start or task.close. An error identifier is an ErrorId variant. A Fix is a record containing an owner role and an ordered list of correction text strings.

**MUST statements:**

- For each hook and error identifier pair, the fix function MUST return a Fix.

### Rationale

Callers need a consistent corrective instruction for each typed hook refusal.

### Success Criteria

**Acceptance Criteria:**

- [ ] Call fix for each hook and error identifier pair and verify the result is a Fix.

### Implementation Notes

Current 0.4.0 behavior. The close-hook BEAD_CLOSED correction in hook.rs differs from the task-close Errors table.