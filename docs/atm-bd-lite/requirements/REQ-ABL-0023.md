# Requirement: A non-blocking finding bead is a child of the phase bead, not its blocker

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-04  
**Owner:** Rand Lee  

---

## REQ-ABL-0023: A non-blocking finding bead is a child of the phase bead, not its blocker

**Status:** Draft  

### Requirement Statement

**MUST NOT statements:**

- The phase bead MUST NOT be blocked by the finding bead of a non-blocking finding.

### Rationale

A non-blocking finding need not hold up its sprint, but it must be fixed before the lite phase ends. Its finding bead is a child of the phase bead (REQ-ABL-0022), and bd refuses to close a parent bead that has an open child, so the phase bead cannot close while the finding is open. A blocks edge to the phase bead would deadlock: bd 1.3.4 propagates blocking from a parent to its children (tested in abd-39g), so the finding's own fix beads, which sit under the phase bead, would be blocked by the finding they fix.

### Success Criteria

**Acceptance Criteria:**

- [ ] For a non-blocking finding, `bd dep list` of the phase bead does not list the finding bead.
- [ ] For a non-blocking finding, `bd show` of the finding bead names the phase bead as its parent.

### Dependencies

**Related:**

- REQ-ABL-0017
- REQ-ABL-0022

### Implementation Notes

Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead."

Ruling, arch-ab 15:19, 4 Dec 2026, agreeing with ab-lead (abd-pz6): a non-blocking finding becomes a child of the phase bead, not a blocker of it. bd 1.3.4 propagates blocking from a parent to its children (tested in abd-39g), so a blocker of the phase also blocks its own fix under the phase and the phase deadlocks; bd refuses to close a parent with an open child, so the phase still cannot close while the finding is open. This replaces "a non-blocking finding -> the phase is blocked-by it" in the quote above.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004