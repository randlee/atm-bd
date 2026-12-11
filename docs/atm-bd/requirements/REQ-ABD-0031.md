# Requirement: One close pass closes finished parent beads bottom-up for any profile

**Status:** Deprecated  
**Version:** 0.6.0  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0031: One close pass closes finished parent beads bottom-up for any profile

**Status:** Deprecated  

### Requirement Statement

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by the coordinator): records describe the one implementation that compiles, and no code is written to match old records. The shared close pass (crates/atm-bd-types/python/atm_bd/cron_pass.py) is called by no profile; the lite cron's parent close is REQ-ABL-0041. The statements below are kept for history.

**MUST statements:**

- In each run, the close pass MUST close every finished parent bead, including a parent bead that a close in the same run finished.

**MUST NOT statements:**

- The close pass MUST NOT close a bead that has no child.
- The close pass MUST NOT close a parent bead that has a stage label.
- The close pass MUST NOT close a bead that is neither the phase epic nor under it.

### Rationale

Agents close the beads they work; a parent bead has no worker, so a cron closes it once its work is done. Every profile's graph needs this (an extension profile as well as atm-bd-lite), and the rule does not depend on the profile, so it lives once in atm_bd where any profile's cron entry can call it. Working bottom-up in one run closes a whole finished chain in one run instead of one level per run. Reading only the bd cache keeps the run inside ATM's 30 s cron limit when one live bd call can take 20 to 30 s.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given a parent bead with no assignee whose children are all closed and whose own parent, also with no assignee, has no other open child, one run of the close pass closes both parent beads.
- [ ] A parent bead with one open child is not closed by the close pass.
- [ ] A parent bead whose children are all closed but that is not ready (blocked) is not closed by the close pass.
- [ ] A parent bead with no assignee, whose children are all closed and whose only blocker the close pass closes in the same run is closed in that run.
- [ ] A parent bead that has an assignee is not closed by the close pass, even when all its children are closed.
- [ ] A bead with no child is not closed by the close pass, even when it has no open child.
- [ ] A parent bead with the label `stage:dev` and no assignee, whose children are all closed and that has no blocker, is not closed by the close pass.
- [ ] A parent bead with no stage label and no assignee, whose children are all closed and that has no blocker, is closed by the close pass.
- [ ] The lite cron and a test profile's cron entry each call the same close pass and each get their phase's finished parent beads closed.
- [ ] Run the close pass with bd on PATH replaced by a wrapper that logs its calls and verify the wrapper logs no bead read.
- [ ] Run one cron run that calls the close pass and then the assignment pass against a Cache adapter that counts its calls and verify list() is called exactly once, the close pass returns which of its closes succeeded, and the assignment pass uses the same beads.
- [ ] A parent bead that is neither the phase epic nor under it, and whose children are all closed, is not closed by the close pass.
- [ ] The phase epic with no assignee, at least one child, no open child and no blocker is closed by the close pass.
- [ ] When the close of one finished parent bead is refused, the run still closes the other finished parent beads and returns the `atm task assign` of the assignable beads.

### Dependencies

**Related:**

- REQ-ABD-0030
- REQ-ABL-0027
- REQ-ABL-0028

### Implementation Notes

Version 0.5.0 (Rand Lee, 5 Dec 2026, relayed by hex-lead and ab-lead, abd-1ua.83), verbatim: "closing wave if every bead is closed would be fine. If beads still open, or beads of a type known to carry tasks shouldn't auto close." A bead with a stage label (dev, fix, qa, review, land, stack) carries a task, so the close pass leaves it to its worker; a bead with no stage label is a container (a wave, sprint, round or the phase epic) and is the only kind the close pass closes. Rand Lee, 5 Dec 2026, relayed by ab-lead (abd-1ua.74), verbatim: "A parent with no children become orphans when children close. If they have no assignee, they need to be closed." A parent with an assignee is left to its assignee. Rand Lee, 5 Dec 2026, relayed by ab-lead (abd-1ua.74), verbatim: "A blocked parent wouldn't show up in bd ready." "More complication is more risk of issues." The close pass has no blocker logic of its own: it takes the cache's readiness, as the assignment pass does. Rand Lee, 5 Dec 2026, relayed by ab-lead (abd-1ua.74): cron considers only beads under the phase epic. Source: Rand Lee, 3 Dec 2026 18:00, relayed by arch-ai: the cron pass becomes profile-agnostic in atm_bd so that sc-runtime phase-g (an extension profile), which has no cron, moves unattended. Scope from hex-lead (an extension profile is the consumer), relayed by the coordinator: that extension needs the bottom-up parent close too, so the shared pass is close plus assign; this record holds the close and REQ-ABD-0030 the assign. The rule is moved from REQ-ABL-0027 (Rand Lee, 2 Dec 2026 16:08 PT, locked, and 16:58 PT: 'No open children' means parent beads whose children are all closed, never a leaf), which now cites this record. Version 0.3.0 (arch-ab review, 3 Dec 2026 14:57, OPEN 4): the close pass closes a parent bead only when all of its children are closed and it has no open blocker, as `plan()` in atm_bd's cron.py already does; a blocker that the same run closes no longer counts as open.

### Related Documents

**Requirements:**

- REQ-ABD-0008

**Architecture Decisions:**

- ADR-ABD-0004