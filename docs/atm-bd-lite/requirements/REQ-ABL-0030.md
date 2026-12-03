# Requirement: QA closes only its own qa bead

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0030: QA closes only its own qa bead

**Status:** Draft  

### Requirement Statement

**MUST NOT statements:**

- A QA agent MUST NOT close any bead other than its own qa bead.

### Rationale

The lite cron closes parent beads and fix agents close their own beads; a QA agent closing a finding, sprint or fix bead would skip those owners.

### Success Criteria

**Acceptance Criteria:**

- [ ] After a QA agent finishes, `bd show` of each bead the QA agent closed shows `stage:` label qa and that QA agent as assignee.

### Dependencies

**Related:**

- REQ-ABL-0027

### Implementation Notes

Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead."

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004