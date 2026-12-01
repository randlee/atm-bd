# Requirement: Parent cycle refusal

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-01  
**Owner:** Rand Lee  

---

## REQ-ABT-0021: Parent cycle refusal

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When the parent-chain walk reaches a cycle, the refusal it stops with MUST carry the error identifier PARENT_CYCLE and name the repeated bead id.
- For the hook task.close and the error identifier PARENT_CYCLE, the fix function of REQ-ABT-0006 MUST return a Fix.

### Rationale

No existing error identifier fits a cycle. CACHE_UNAVAILABLE's Fix points at the cache, which is the wrong remedy for a parent chain that loops; naming the repeated bead id tells the owner which parent link to correct.

### Success Criteria

**Acceptance Criteria:**

- [ ] Walk from a bead in a chain where bead A's parent is bead B and bead B's parent is bead A and verify the refusal carries the error identifier PARENT_CYCLE and names the repeated bead id.
- [ ] Call the fix function with task.close and PARENT_CYCLE and verify it returns a Fix.

### Dependencies

**Requires:**

- REQ-ABL-0007
- REQ-ABT-0006

**Related:**

- REQ-ABT-0019

### Implementation Notes

Source: ab-lead decision, 1 Dec 2026, under Rand's delegation "You can approve error ids". No existing ErrorId fits a cycle; CACHE_UNAVAILABLE's fix text points at the cache, which is the wrong remedy. PARENT_CYCLE is not yet an ErrorId variant in crates/atm-bd-types/src/hook.rs.