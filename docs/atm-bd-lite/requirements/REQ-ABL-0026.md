# Requirement: A failed fix gets the next round under the same finding bead

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0026: A failed fix gets the next round under the same finding bead

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- After a failed fix in round N, round N+1 MUST be created under the same finding bead.

### Rationale

A new round keeps each attempt's fix and QA result as separate beads instead of reopening closed ones, and keeping it under the same finding bead keeps the finding's history together.

### Success Criteria

**Acceptance Criteria:**

- [ ] After qa r1 of a finding closes with a FINDINGS QA verdict, the finding bead has the children fix r2 and qa r2.
- [ ] After qa r1 of a finding closes with a PASS QA verdict, the finding bead has no fix r2 child.

### Dependencies

**Related:**

- REQ-ABL-0025

### Implementation Notes

Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead."

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004