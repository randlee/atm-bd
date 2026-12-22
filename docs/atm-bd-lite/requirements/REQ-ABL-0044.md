# Requirement: The lite cron reads each tick's phase beads with one bd list

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABL-0044: The lite cron reads each tick's phase beads with one bd list

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each tick of the lite cron MUST read its phase's beads with at most one phase-scoped bd list, made through the bd collector.
- The lite cron MUST take a tick's ready beads from `ready_ids` applied to the rows that tick read.

**MUST NOT statements:**

- The lite cron MUST NOT return a task.assign action for an anchor bead.
- The lite cron MUST NOT return a task.assign action for a ready bead that has no assignee.

### Rationale

Cron and hooks must keep the cached bd rows current: reading through the bd collector (REQ-ABD-0097) means every successful tick read rewrites the phase bead cache file (REQ-ABD-0093), so other readers see fresh rows. One read per tick keeps the tick inside its deadline: the parent close, the nag and dispatch all work from the same rows. Readiness comes from the one library calculation, `ready_ids` in `python/atm_bd/ready.py` (REQ-ABD-0092), instead of a cron-local copy. Anchor beads stay out of dispatch. A ready bead with no assignee names no agent, so the cron has no one to assign it to and leaves it for the lead.

### Success Criteria

**Acceptance Criteria:**

- [ ] A tick for phase p1 with no closable parent and a recording bd runner records at most one bd call, a `bd list` made through the bd collector, and the phase bead cache file for p1 is rewritten with that call's rows.
- [ ] In a real bd repository holding phase-p1 beads that are open, in progress, deferred, blocked, unblocked, closed, a parent with a blocker, and phase-p1 plus anchor, and a phase-p2 bead, the ready beads of a tick equal `ready_ids` applied to that tick's rows, and the cron code holds no other readiness calculation.
- [ ] A tick for phase p1 whose rows hold an assigned phase-p1 bead and an assigned phase-p1 plus anchor bead returns one task.assign action, for the phase-p1 bead.
- [ ] A tick whose ready beads include one with no assignee returns no task.assign action for that bead.

### Dependencies

**Related:**

- REQ-ABL-0039
- REQ-ABD-0060
- REQ-ABD-0008
- REQ-ABL-0028
- REQ-ABD-0092
- REQ-ABD-0093
- REQ-ABD-0097

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026 (18:44), relayed by arch-ai: bd_cache_rs is not usable; the lite cron reads ready beads with exactly `bd ready -l phase-<phase> --exclude-label anchor -n 0 --json` and skips beads with no assignee; the close pass uses bd list with the same scope plus bd close; atm_bd.beads.Cache, the hand-built readiness and every bd_cache_rs reference are deleted; lite's rules are otherwise unchanged. First implemented in PR #206; a bead with no assignee is skipped in atm_bd.cron_collect.assign_actions. Replaces REQ-ABD-0008 and REQ-ABL-0028.

Amended 2026-12-18 (version 0.2.0) for Rand Lee's cron ruling of 18 Dec 2026, fix bead abd-phase-d.9.d9-r6-fix (PR #498): each tick makes one `bd list -l phase-<phase> --all -n 0 --json` read, through atm_bd.bd.Bd.phase with include_closed and include_anchors, in plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py; ready beads are derived from those rows by atm_bd.cron_collect.ready_beads, replacing the separate `bd ready` read. Tested by plugins/atm-bd-lite/tests/test_cron.py test_ready_and_parent_queries_are_exactly_phase_scoped and test_real_bd_ready_matches_phase_list.

Amended 2026-12-22 (version 0.3.0) for Rand Lee's rulings of 22 Dec 2026 ("it is important that cron and hooks update cached bd"; "switch cron readiness to ready.py, keep the anchor skip"): the tick reads through the bd collector, which refreshes the phase bead cache file, with at most one `bd list` per tick; ready beads come from `ready_ids`; anchor beads are never dispatched.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004