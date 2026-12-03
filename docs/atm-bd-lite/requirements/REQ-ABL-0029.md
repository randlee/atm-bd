# Requirement: The lite cron assigns the beads its close pass released

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0029: The lite cron assigns the beads its close pass released

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- After closing beads, the lite cron MUST run `atm task assign` for each released bead of that cron pass.

### Rationale

Closing a bead can unblock the next bead; assigning it in the same cron pass starts the next work without waiting for another run.

### Success Criteria

**Acceptance Criteria:**

- [ ] When a cron pass closes the only blocker of a bead, the commands that cron pass returns include `atm task assign` for that bead.
- [ ] A bead that is still blocked by an open bead gets no `atm task assign` from the cron pass.

### Dependencies

**Related:**

- REQ-ABL-0027
- REQ-ABL-0008

### Implementation Notes

Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead."

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004