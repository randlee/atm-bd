# Requirement: Each lite cron pass completes within the declared CRON_TIMEOUT_MS

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0028: Each lite cron pass completes within the declared CRON_TIMEOUT_MS

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- The lite cron MUST declare CRON_TIMEOUT_MS as 30000.
- Each cron pass MUST complete within CRON_TIMEOUT_MS when ATM runs it against the fixture cache.

### Rationale

The cron budget is ATM's cron limit. ATM enforces the declared CRON_TIMEOUT_MS: it kills a run that exceeds it and reports ATM_HOOK_TIMEOUT (atm-core ADR-069). The cron reads beads only through the Cache adapter (REQ-ABD-0008), so the fixture cache is a realistic input. The fixture size of 500 beads was chosen for this record because atm-bd has no sized cache fixture yet.

### Success Criteria

**Acceptance Criteria:**

- [ ] The lite cron's source declares CRON_TIMEOUT_MS = 30000.
- [ ] A full cron pass run by ATM against the fixture cache of 500 beads completes, and ATM reports no ATM_HOOK_TIMEOUT for that run.

### Dependencies

**Related:**

- REQ-ABD-0008
- REQ-ABL-0027
- REQ-ABL-0029

### Implementation Notes

Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead." Ruling, Rand Lee, 2 Dec 2026 16:58 PT: the cron budget is ATM's cron limit; the lite cron declares CRON_TIMEOUT_MS = 30000; the whole tick, as ATM runs it, completes within the declared CRON_TIMEOUT_MS; ATM enforces it (run killed -> ATM_HOOK_TIMEOUT, per ADR-069); tested against a fixture cache of a stated size. 'No open children' means parent beads whose children are all closed, never a leaf; a failed fix is a qa rN closed with FINDINGS.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004