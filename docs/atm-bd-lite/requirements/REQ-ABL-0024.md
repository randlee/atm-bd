# Requirement: Each sprint bead is blocked by the previous sprint bead

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0024: Each sprint bead is blocked by the previous sprint bead

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each sprint bead that has a previous sprint bead MUST be blocked by that previous sprint bead.

### Rationale

A sprint must not start until the sprint before it closes; once the previous sprint bead is closed, bd no longer counts it as a blocker, so the next sprint becomes ready.

### Success Criteria

**Acceptance Criteria:**

- [ ] For the second sprint bead of a lite phase, `bd dep list` lists the first sprint bead as a blocker.
- [ ] While the first sprint bead is not closed, `bd ready` does not list the second sprint bead.
- [ ] The first sprint bead of a lite phase has no sprint bead as a blocker.

### Dependencies

**Related:**

- REQ-ABL-0022

### Implementation Notes

Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead."

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004