# Requirement: Each lite cron pass has a bounded amount of work

**Status:** Deprecated  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABL-0028: Each lite cron pass has a bounded amount of work

**Status:** Deprecated  

Deprecated 2026-12-10 by Rand Lee's ruling (18:44, relayed by arch-ai): bd_cache_rs is not usable; the lite cron reads ready beads with `bd ready -l phase-<phase> --exclude-label anchor -n 0 --json` and atm_bd.beads.Cache is deleted. Replaced by REQ-ABL-0044. The statements below are kept for history.

### Requirement Statement

**MUST statements:**

- The lite cron MUST declare CRON_TIMEOUT_MS as 30000.
- Each cron pass MUST call the Cache adapter's list() exactly once.

### Rationale

The cron budget is ATM's cron limit. ATM enforces the declared CRON_TIMEOUT_MS: it kills a run that exceeds it and reports ATM_HOOK_TIMEOUT (atm-core ADR-069). A live bd call can take 20 to 30 s, so a pass that runs bd can exceed the limit; the pass reads only the bd cache (REQ-ABD-0008), in one list() call of the phase. Its work is then bounded by the phase's size and not by bd's speed, and a test checks that bound deterministically instead of timing the pass. The fixture size of 500 beads was chosen for this record because atm-bd has no sized cache fixture yet.

### Success Criteria

**Acceptance Criteria:**

- [ ] The lite cron's source declares CRON_TIMEOUT_MS = 30000.
- [ ] Run a cron pass against the fixture cache with bd on PATH replaced by a wrapper that logs its calls, and verify the wrapper logs no call.
- [ ] Run a cron pass against the fixture cache through a Cache adapter that counts its calls, and verify it records exactly one list() call, for the phase, and no other read.
- [ ] Run a cron pass against the fixture cache, whose 500 beads include 499 parent beads, and verify the pass returns at most 499 closes, one per parent bead with no open child.
- [ ] No test asserts a wall-clock time for a cron pass; ATM enforces CRON_TIMEOUT_MS.

### Dependencies

**Related:**

- REQ-ABD-0008
- REQ-ABL-0027
- REQ-ABL-0029

### Implementation Notes

Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead." Ruling, Rand Lee, 2 Dec 2026 16:58 PT: the cron budget is ATM's cron limit; the lite cron declares CRON_TIMEOUT_MS = 30000; the whole tick, as ATM runs it, completes within the declared CRON_TIMEOUT_MS; ATM enforces it (run killed -> ATM_HOOK_TIMEOUT, per ADR-069); tested against a fixture cache of a stated size. 'No open children' means parent beads whose children are all closed, never a leaf; a failed fix is a qa rN closed with FINDINGS. Ruling, Rand Lee, 3 Dec 2026 15:42 (Q32): "30 s: ATM's cron limit is 30 s; plan the work so slow bd calls (20-30 s) don't hurt us, i.e. the cron pass works from the bd cache." The former statement that each pass completes within CRON_TIMEOUT_MS against the fixture cache is replaced by a deterministic work bound; the 30 s limit stays enforced by ATM.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004