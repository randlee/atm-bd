# Requirement: atm-bd start error identifiers

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  

---

## REQ-ABT-0025: atm-bd start error identifiers

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each start error MUST be an error identifier.

### Rationale

atm-bd start reports every failed start check as the standard error, so each failure needs an ErrorId; atm-bd stop reports its failures with the same error ids. atm-bd start and atm-bd stop also refuse with ATM_UNAVAILABLE when an atm command they run fails to start, exits non-zero unexpectedly, returns output it cannot read, or does not finish within the 30 s start/stop command timeout.

### Success Criteria

**Acceptance Criteria:**

- [ ] Verify PHASE_CONFIG_INVALID, PHASE_BEADS_INVALID, PLUGIN_UNAVAILABLE and PLUGIN_FINDINGS are variants of ErrorId.
- [ ] Verify ATM_UNAVAILABLE is a variant of ErrorId in the published atm-bd-types release that atm-bd depends on.

### Dependencies

**Requires:**

- REQ-ABT-0006

**Related:**

- REQ-ABT-0023
- REQ-ABD-0001

### Implementation Notes

Source: ab-lead rulings for PR #32 (2 Dec 2026): the four ids are approved, and the fix-table row key for them is the command, atm-bd.start or atm-bd.stop, not a hook. Rows under atm-bd.stop are added when a stop failure is recorded. ATM_UNAVAILABLE approved by ab-lead (3 Dec 2026) for atm-bd start and atm-bd stop when an atm command fails to start, exits non-zero unexpectedly, or times out after 30 s; like the other new ids it needs an atm-bd-types release before atm-bd can use it.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0001
