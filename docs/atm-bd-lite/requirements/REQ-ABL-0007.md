# Requirement: Parent-chain walk ends at a root

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-12-01  
**Owner:** Rand Lee  

---

## REQ-ABL-0007: Parent-chain walk ends at a root

**Status:** Draft  

### Requirement Statement

Definitions: A bead's parent is the bead it is recorded under. The parent-chain walk visits a bead, then its parent, then that parent's parent, and so on.

**MUST statements:**

- The parent-chain walk MUST stop at the first bead it visits that has no parent.

### Rationale

A defined end point keeps the walk finite on any parent chain.

### Success Criteria

**Acceptance Criteria:**

- [ ] Walking from a bead whose parent has no parent visits exactly those two beads and stops.

### Dependencies

**Related:**

- REQ-ABL-0003

### Implementation Notes

Source: arch-ai ruling, relayed by ab-lead in task-ab-quality-close-hook-records.md. Related: REQ-ABL-0003 (parent chain ownership). Anchor id: none. Ruling (arch-ai, 1 Dec, "STOP and undo: parent-chain ownership"): bd refuses a cycle when a parent edge is written, so the walk needs no cycle refusal; the cycle statement, definition, criterion and rationale were removed.
