# Requirement: INBOX_NOT_CLEAR task-close refusal

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-01  
**Owner:** Rand Lee  

---

## REQ-ABT-0020: INBOX_NOT_CLEAR task-close refusal

**Status:** Draft  

### Requirement Statement

Definitions: INBOX_NOT_CLEAR is an error identifier, as REQ-ABT-0006 defines that term. A Fix and the fix lookup are as defined in REQ-ABT-0006.

**MUST statements:**

- INBOX_NOT_CLEAR MUST be an error identifier.
- For hook task.close and error identifier INBOX_NOT_CLEAR, the fix lookup MUST return a Fix.

### Rationale

INBOX_NOT_CLEAR is a close-hook refusal any profile can give, so it lives in the shared crate beside the fix lookup.

The shared crate supplies the vocabulary: the error identifier and its Fix. Whether a task close is refused with INBOX_NOT_CLEAR is the adopting profile's policy, recorded in that profile's records; for hexide-lite, these are hexide-bd's HXB close-hook records. The close transitions of atm-bd-lite's REQ-ABL records are unchanged.

### Success Criteria

**Acceptance Criteria:**

- [ ] Verify INBOX_NOT_CLEAR is a variant of ErrorId.
- [ ] Call fix with task.close and INBOX_NOT_CLEAR and verify the result is a Fix.

### Dependencies

**Requires:**

- REQ-ABT-0006

### Implementation Notes

Named by the arch-ai step-3 ruling (ab-lead-step3-rulings.md, "The two ErrorIds", items 1 and 2): INBOX_NOT_CLEAR lives in the shared crate atm-bd-types. Not yet in crates/atm-bd-types/src/hook.rs ErrorId.

Scope: arch-ai ruling of 1 Dec 11:50 PT (option B): "The shared crate supplies the vocabulary (ErrorId and Fix); each profile decides policy." The earlier MUST that the task-close hook refuse a task close with INBOX_NOT_CLEAR is dropped; that policy belongs to each adopting profile.
