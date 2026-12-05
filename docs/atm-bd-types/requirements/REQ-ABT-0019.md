# Requirement: Bead not closed refusal

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-01  
**Owner:** Rand Lee  

---

## REQ-ABT-0019: Bead not closed refusal

**Status:** Draft  

### Requirement Statement

Definitions: BEAD_NOT_CLOSED is an error identifier, as REQ-ABT-0006 defines that term. A Fix and the fix function are as REQ-ABT-0006 defines them.

**MUST statements:**

- BEAD_NOT_CLOSED MUST be an error identifier.
- For the hook task.close and the error identifier BEAD_NOT_CLOSED, the fix function of REQ-ABT-0006 MUST return a Fix.

### Rationale

The name BEAD_NOT_CLOSED covers every status other than closed; a name such as BEAD_OPEN would miss a bead that is in progress, blocked or deferred.

The shared crate supplies the vocabulary: the error identifier and its Fix. Whether a task close is refused with BEAD_NOT_CLOSED is the adopting profile's policy, recorded in that profile's records; for hexide-lite, these are hexide-bd's HXB close-hook records. The close transitions of atm-bd-lite's REQ-ABL records are unchanged.

### Success Criteria

**Acceptance Criteria:**

- [ ] Verify BEAD_NOT_CLOSED is a variant of ErrorId.
- [ ] Call the fix function with task.close and BEAD_NOT_CLOSED and verify it returns a Fix.

### Dependencies

**Requires:**

- REQ-ABT-0006

### Implementation Notes

Source: ab-lead step 3 rulings (ab-lead-step3-rulings.md), section "The two ErrorIds hex-lead asked for", items 1 and 2. BEAD_NOT_CLOSED is not yet an ErrorId variant in crates/atm-bd-types/src/hook.rs.

Scope: arch-ai ruling of 1 Dec 11:50 PT (option B): "The shared crate supplies the vocabulary (ErrorId and Fix); each profile decides policy." The earlier MUST that the task-close hook refuse a task close with BEAD_NOT_CLOSED is dropped; that policy belongs to each adopting profile.
