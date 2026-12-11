# Requirement: The lite cron closes finished parent beads through the shared close pass

**Status:** Deprecated  
**Version:** 0.5.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABL-0027: The lite cron closes finished parent beads through the shared close pass

**Status:** Deprecated  

### Requirement Statement

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by the coordinator): records describe the one implementation that compiles, and no code is written to match old records. The lite cron calls no shared close pass; it closes finished parents itself: REQ-ABL-0041. The statements below are kept for history.

**MUST statements:**

- The lite cron MUST call the close pass in each cron pass.

### Rationale

The rule is shared by every profile and lives in atm_bd's close pass (REQ-ABD-0031); this record applies it to the lite graph. Agents close the beads they work; a parent bead has no worker, so the lite cron closes it once its work is done. Working bottom-up in one pass closes a whole finished chain (round beads, finding bead, sprint bead) in one run instead of one level per run.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given a finding bead whose round beads are all closed and whose sprint bead has no other open child, and both of which have no stage label, have no assignee and are ready (unblocked), one cron pass closes the finding bead and the sprint bead.
- [ ] A parent bead with one open child is not closed by a cron pass.
- [ ] A parent bead that has an assignee is not closed by a cron pass, even when all its children are closed.
- [ ] A parent bead that has a stage label is not closed by a cron pass, even when all its children are closed.
- [ ] A bead with no child is not closed by a cron pass, even when it has no open child.

### Dependencies

**Related:**

- REQ-ABD-0031
- REQ-ABD-0008
- REQ-ABL-0028
- REQ-ABL-0029

### Implementation Notes

Version 0.4.0: Rand Lee, 5 Dec 2026, relayed by hex-lead and ab-lead (abd-1ua.83), verbatim: "closing wave if every bead is closed would be fine. If beads still open, or beads of a type known to carry tasks shouldn't auto close." A parent bead with a stage label carries a task and is left to its worker. Rand Lee, 5 Dec 2026, relayed by ab-lead (abd-1ua.74), verbatim: "A parent with no children become orphans when children close. If they have no assignee, they need to be closed." A parent with an assignee is left to its assignee. Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead." Ruling, Rand Lee, 2 Dec 2026 16:58 PT: the cron budget is ATM's cron limit; the lite cron declares CRON_TIMEOUT_MS = 30000; the whole tick, as ATM runs it, completes within the declared CRON_TIMEOUT_MS; ATM enforces it (run killed -> ATM_HOOK_TIMEOUT, per ADR-069); tested against a fixture cache of a stated size. 'No open children' means parent beads whose children are all closed, never a leaf; a failed fix is a qa rN closed with FINDINGS. Ruling, Rand Lee, 3 Dec 2026 18:00, relayed by arch-ai, with scope from hex-lead: the close is profile-agnostic in atm_bd (REQ-ABD-0031); version 0.2.0 moves the close rule there, including the MUST NOT on closing a bead with no child, and this record keeps the lite graph's criteria.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004