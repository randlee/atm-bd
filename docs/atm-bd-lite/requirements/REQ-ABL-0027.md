# Requirement: The lite cron closes every parent bead with no open child, bottom-up, in one pass

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0027: The lite cron closes every parent bead with no open child, bottom-up, in one pass

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- In each cron pass, the lite cron MUST close every parent bead that has no open child, including a parent bead whose last open child it closed in the same cron pass.

**MUST NOT statements:**

- The lite cron MUST NOT close a bead that has no child.

### Rationale

Agents close the beads they work; a parent bead has no worker, so the lite cron closes it once its work is done. Working bottom-up in one pass closes a whole finished chain (round beads, finding bead, sprint bead) in one run instead of one level per run.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given a finding bead whose round beads are all closed and whose sprint bead has no other open child, one cron pass closes the finding bead and the sprint bead.
- [ ] A parent bead with one open child is not closed by a cron pass.
- [ ] A bead with no child is not closed by a cron pass, even when it has no open child.

### Dependencies

**Related:**

- REQ-ABD-0008
- REQ-ABL-0028
- REQ-ABL-0029

### Implementation Notes

Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead." Ruling, Rand Lee, 2 Dec 2026 16:58 PT: the cron budget is ATM's cron limit; the lite cron declares CRON_TIMEOUT_MS = 30000; the whole tick, as ATM runs it, completes within the declared CRON_TIMEOUT_MS; ATM enforces it (run killed -> ATM_HOOK_TIMEOUT, per ADR-069); tested against a fixture cache of a stated size. 'No open children' means parent beads whose children are all closed, never a leaf; a failed fix is a qa rN closed with FINDINGS.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004