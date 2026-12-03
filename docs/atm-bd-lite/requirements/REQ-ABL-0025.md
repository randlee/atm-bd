# Requirement: Round beads are children of the finding bead, and qa rN is blocked by fix rN

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0025: Round beads are children of the finding bead, and qa rN is blocked by fix rN

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each round bead MUST be a child of the finding bead.
- Each qa rN bead MUST be blocked by the fix rN bead of the same round.

### Rationale

Holding the round beads under the finding bead keeps a finding's whole fix history in one place. QA checks a fix only after the fix is done.

### Success Criteria

**Acceptance Criteria:**

- [ ] `bd show` of a fix r1 bead and of a qa r1 bead names the finding bead as the parent of each.
- [ ] `bd dep list` of a qa r1 bead lists the fix r1 bead of the same finding as a blocker.

### Dependencies

**Related:**

- REQ-ABL-0026

### Implementation Notes

Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead."

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004