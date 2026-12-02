# Requirement: atm-bd start error identifiers

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABT-0025: atm-bd start error identifiers

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each start error MUST be an error identifier.

### Rationale

atm-bd start reports every failed start check as the standard error, so each failure needs an ErrorId.

### Success Criteria

**Acceptance Criteria:**

- [ ] Verify PHASE_CONFIG_INVALID, PHASE_BEADS_INVALID, PLUGIN_UNAVAILABLE and PLUGIN_FINDINGS are variants of ErrorId.

### Dependencies

**Requires:**

- REQ-ABT-0006

**Related:**

- REQ-ABT-0023
- REQ-ABD-0001

### Implementation Notes

Source: ab-lead rulings for PR #32 (2 Dec 2026): the four ids are approved, and the fix-table row key for them is the command, atm-bd.start or atm-bd.stop, not a hook. Rows under atm-bd.stop are added when a stop failure is recorded.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0001
