# Requirement: The lite cron reads ready beads from bd ready

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABL-0044: The lite cron reads ready beads from bd ready

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each tick of the lite cron MUST read ready beads only with `bd ready -l phase-<phase> --exclude-label anchor -n 0 --json`, where `<phase>` is the tick's phase.

**MUST NOT statements:**

- The lite cron MUST NOT return a task.assign action for a ready bead that has no assignee.

### Rationale

bd computes readiness from parent and blocks edges, so the cron takes bd's own answer instead of rebuilding readiness from a cache. The phase label scopes the read to the tick's phase and the anchor exclusion keeps anchor beads out of dispatch. A ready bead with no assignee names no agent, so the cron has no one to assign it to and leaves it for the lead.

### Success Criteria

**Acceptance Criteria:**

- [ ] A tick for phase p1 with a recording reader records the call `bd ready -l phase-p1 --exclude-label anchor -n 0 --json`, and every bd call it makes starts with `-l phase-p1 --exclude-label anchor` after the subcommand.
- [ ] In a real bd repository holding assigned ready beads labelled phase-p1, phase-p2, phase-p1 plus anchor, and no label, a tick for phase p1 returns one task.assign action, for the phase-p1 bead; the other-phase, anchor and unlabelled ready beads are held and none is assigned.
- [ ] A tick whose ready beads include one with no assignee returns no task.assign action for that bead.

### Dependencies

**Related:**

- REQ-ABL-0039
- REQ-ABD-0060
- REQ-ABD-0008
- REQ-ABL-0028

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026 (18:44), relayed by arch-ai: bd_cache_rs is not usable; the lite cron reads ready beads with exactly `bd ready -l phase-<phase> --exclude-label anchor -n 0 --json` and skips beads with no assignee; the close pass uses bd list with the same scope plus bd close; atm_bd.beads.Cache, the hand-built readiness and every bd_cache_rs reference are deleted; lite's rules are otherwise unchanged. Implemented in PR #206 at plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py:31-34 (phase scope and the bd ready read, after close_parents at :30) and crates/atm-bd-types/python/atm_bd/cron_collect.py:101-104 (a bead with no assignee is skipped). Tested by plugins/atm-bd-lite/tests/test_cron.py test_ready_and_parent_queries_are_exactly_phase_scoped and test_real_bd_ready_scope_and_failure. Replaces REQ-ABD-0008 and REQ-ABL-0028.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004