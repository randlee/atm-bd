# Requirement: Parent-chain walk ends at a root and refuses on a cycle

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABL-0007: Parent-chain walk ends at a root and refuses on a cycle

**Status:** Draft  

### Requirement Statement

Definitions: A bead's parent is the bead it is recorded under. The parent-chain walk visits a bead, then its parent, then that parent's parent, and so on. A cycle is present when the walk reaches a bead it has already visited.

**MUST statements:**

- The parent-chain walk MUST stop at the first bead it visits that has no parent.
- When the parent-chain walk reaches a cycle, it MUST stop with a refusal.

### Rationale

A defined end point and a refusal on a cycle keep the walk finite on any parent chain.

### Success Criteria

**Acceptance Criteria:**

- [ ] Walking from a bead whose parent has no parent visits exactly those two beads and stops.
- [ ] Walking from a bead in a chain where bead A's parent is bead B and bead B's parent is bead A stops with a refusal.

### Dependencies

**Related:**

- REQ-ABL-0003

### Implementation Notes

Source: arch-ai ruling, relayed by ab-lead in task-ab-quality-close-hook-records.md. Related: REQ-ABL-0003 (parent chain ownership). Anchor id: none.