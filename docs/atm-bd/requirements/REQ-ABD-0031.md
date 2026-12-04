# Requirement: One close pass closes finished parent beads bottom-up for any profile

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  

---

## REQ-ABD-0031: One close pass closes finished parent beads bottom-up for any profile

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- In each run, the close pass MUST close every parent bead that has no open child, including a parent bead whose last open child it closed in the same run.

**MUST NOT statements:**

- The close pass MUST NOT close a bead that has no child.

### Rationale

Agents close the beads they work; a parent bead has no worker, so a cron closes it once its work is done. Every profile's graph needs this (hexide-lite as well as atm-bd-lite), and the rule does not depend on the profile, so it lives once in atm_bd where any profile's cron entry can call it. Working bottom-up in one run closes a whole finished chain in one run instead of one level per run. Reading only the bd cache keeps the run inside ATM's 30 s cron limit when one live bd call can take 20 to 30 s.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given a parent bead whose children are all closed and whose own parent has no other open child, one run of the close pass closes both parent beads.
- [ ] A parent bead with one open child is not closed by the close pass.
- [ ] A bead with no child is not closed by the close pass, even when it has no open child.
- [ ] The lite cron and a test profile's cron entry each call the same close pass and each get their phase's finished parent beads closed.
- [ ] Run the close pass with bd on PATH replaced by a wrapper that logs its calls and verify the wrapper logs no bead read.
- [ ] Run one cron run that calls the close pass and then the assignment pass against a Cache adapter that counts its calls and verify list() is called exactly once, the close pass returns which of its closes succeeded, and the assignment pass uses the same beads.

### Dependencies

**Related:**

- REQ-ABD-0030
- REQ-ABL-0027
- REQ-ABL-0028

### Implementation Notes

Source: Rand Lee, 3 Dec 2026 18:00, relayed by arch-ai: the cron pass becomes profile-agnostic in atm_bd so that sc-runtime phase-g (hexide-lite), which has no cron, moves unattended. Scope from hex-lead (hexide-lite is the consumer), relayed by the coordinator: hexide needs the bottom-up parent close too, so the shared pass is close plus assign; this record holds the close and REQ-ABD-0030 the assign. The rule is moved from REQ-ABL-0027 (Rand Lee, 2 Dec 2026 16:08 PT, locked, and 16:58 PT: 'No open children' means parent beads whose children are all closed, never a leaf), which now cites this record.

### Related Documents

**Requirements:**

- REQ-ABD-0008

**Architecture Decisions:**

- ADR-ABD-0004