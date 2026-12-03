# Requirement: The phase bead is blocked by each non-blocking finding bead

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0023: The phase bead is blocked by each non-blocking finding bead

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- The phase bead MUST be blocked by the finding bead of each non-blocking finding.

### Rationale

A non-blocking finding need not hold up its sprint, but it must be fixed before the lite phase ends.

### Success Criteria

**Acceptance Criteria:**

- [ ] For a non-blocking finding, `bd dep list` of the phase bead lists the finding bead as a blocker.

### Dependencies

**Related:**

- REQ-ABL-0017
- REQ-ABL-0022

### Implementation Notes

Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead."

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004