# Requirement: The lite cron reads each tick's phase beads with one bd list

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-18  
**Owner:** Rand Lee  

---

## REQ-ABL-0044: The lite cron reads each tick's phase beads with one bd list

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each tick of the lite cron MUST read beads from bd only with one `bd list -l phase-<phase> --all -n 0 --json` call, where `<phase>` is the tick's phase.

**MUST NOT statements:**

- The lite cron MUST NOT return a task.assign action for a ready bead that has no assignee.

### Rationale

One read per tick keeps the tick inside its deadline: the parent close, the nag and dispatch all work from the same rows. The phase label scopes the read to the tick's phase; `--all` includes closed beads, which the parent close and the nag need. The cron derives ready beads from those rows (open, not labelled anchor, and with no open blocker on the bead or any ancestor), which matches what `bd ready -l phase-<phase> --exclude-label anchor` reports, so anchor beads stay out of dispatch. A ready bead with no assignee names no agent, so the cron has no one to assign it to and leaves it for the lead.

### Success Criteria

**Acceptance Criteria:**

- [ ] A tick for phase p1 with no closable parent and a recording bd runner records exactly one bd call, `bd list -l phase-p1 --all -n 0 --json`.
- [ ] In a real bd repository holding phase-p1 beads that are open, in progress, deferred, blocked, unblocked, closed, a parent with a blocker, and phase-p1 plus anchor, and a phase-p2 bead, the ready beads derived from `bd list -l phase-p1 --all -n 0 --json` are the same set that `bd ready -l phase-p1 --exclude-label anchor -n 0 --json` returns.
- [ ] A tick for phase p1 whose rows hold an assigned phase-p1 bead and an assigned phase-p1 plus anchor bead returns one task.assign action, for the phase-p1 bead.
- [ ] A tick whose ready beads include one with no assignee returns no task.assign action for that bead.

### Dependencies

**Related:**

- REQ-ABL-0039
- REQ-ABD-0060
- REQ-ABD-0008
- REQ-ABL-0028

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026 (18:44), relayed by arch-ai: bd_cache_rs is not usable; the lite cron reads ready beads with exactly `bd ready -l phase-<phase> --exclude-label anchor -n 0 --json` and skips beads with no assignee; the close pass uses bd list with the same scope plus bd close; atm_bd.beads.Cache, the hand-built readiness and every bd_cache_rs reference are deleted; lite's rules are otherwise unchanged. First implemented in PR #206; a bead with no assignee is skipped in atm_bd.cron_collect.assign_actions. Replaces REQ-ABD-0008 and REQ-ABL-0028.

Amended 2026-12-18 (version 0.2.0) for Rand Lee's cron ruling of 18 Dec 2026, fix bead abd-phase-d.9.d9-r6-fix (PR #498): each tick makes one `bd list -l phase-<phase> --all -n 0 --json` read, through atm_bd.bd.Bd.phase with include_closed and include_anchors, in python/atm_bd_lite/assets/skills/atm-bd-lite/scripts/atm-bd-cron-impl.py; ready beads are derived from those rows by atm_bd.ready.ready_ids (the one readiness calculation, phase m), skipping anchors, replacing the separate `bd ready` read. Tested by plugins/atm-bd-lite/tests/test_cron.py test_ready_and_parent_queries_are_exactly_phase_scoped and test_real_bd_ready_matches_phase_list.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004