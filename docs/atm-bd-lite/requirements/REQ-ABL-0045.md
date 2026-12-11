# Requirement: The lite cron refuses a tick whose bd command fails, naming the command and its fix

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-11  
**Last Updated:** 2026-12-11  
**Owner:** Rand Lee  

---

## REQ-ABL-0045: The lite cron refuses a tick whose bd command fails, naming the command and its fix

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When the tick's phase-scoped `bd ready` or `bd list` read fails, the lite cron MUST return a refused result whose message names that bd command and its fix.

### Rationale

A failed bd call that passes through silently hides the failure from the lead, so the tick is refused and its message names the exact bd command line and the fix, so the failure is visible and can be repaired. A failed `bd close` of a parent raises CronFailure in atm_bd.close_parents (REQ-ABD-0060), so it also ends the tick refused.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a forced failure of a `bd ready ...` call in a tick, the lite cron's reply is refused, and its message contains the full bd command line and the text "Run `<cmd>` in the repo; check bd is on PATH and the phase beads db opens.", where `<cmd>` is that command line.

### Dependencies

**Related:**

- REQ-ABL-0044
- REQ-ABD-0060

### Implementation Notes

Source: arch-ai's ruling of 11 Dec 2026 (option b), citing Rand Lee's rule of 10 Dec 2026 (19:09) that cron failures must be visible and never passed through silently. Implemented in PR #206 at plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py:31-34 (the bd ready read), crates/atm-bd-types/python/atm_bd/cron_collect.py:44 (the bd list read in close_parents, which raises CronFailure naming the command and its fix at crates/atm-bd-types/python/atm_bd/cron_collect.py:32-42), plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py:56-57 (a CronFailure becomes the refused result) and plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py:58-70 (a failed bd ready becomes a refused result naming the command and its fix). Tested by plugins/atm-bd-lite/tests/test_cron.py test_bd_read_failure_is_refused.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004