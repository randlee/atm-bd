# Requirement: Task close route transactions

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0055: Task close route transactions

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm-bd compile <profile>` MUST derive a transaction graph edge from each task.close route.

### Rationale

Each task.close route is a transaction in the profile graph.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given task.close routes, verify that the compiler derives a transaction graph edge from each route.

### Dependencies

**Related:**

- REQ-ABD-0040
- REQ-ABD-0053

### Implementation Notes

Source: Rand's bead `abd-l7i`, input (1): “every edge a transaction: ... task.close route.” The owner allocated task.close routes as transaction graph edges to this record.

### Related Documents

**Requirements:**

- REQ-ABD-0040
- REQ-ABD-0053
