# Requirement: profile graph and transaction evidence

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-08  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0040: profile graph and transaction evidence

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm-bd compile <profile>` MUST represent the profile as a profile graph.

### Rationale

The profile graph describes the work in a profile through transactions.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given a profile, inspect each edge of its profile graph and verify that it represents a transaction.

### Dependencies

**Related:**

- REQ-ABD-0036
- REQ-ABD-0038

### Implementation Notes

Source: Rand's profile-graph direction, relayed in bead `abd-l7i`, input (1). The owner allocated transaction-source details to REQ-ABD-0053 and the prose-evidence prohibition to REQ-ABD-0054.

### Related Documents

**Requirements:**

- REQ-ABD-0036
- REQ-ABD-0038
