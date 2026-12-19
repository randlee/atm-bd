# Requirement: The lite cron refuses a tick whose bd list read fails, naming the command and its fix

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-11  
**Last Updated:** 2026-12-18  
**Owner:** Rand Lee  

---

## REQ-ABL-0045: The lite cron refuses a tick whose bd list read fails, naming the command and its fix

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When the tick's phase-scoped `bd list` read fails, the lite cron MUST return a refused result whose message names that bd command and its fix.

### Rationale

A failed bd call that passes through silently hides the failure from the lead, so the tick is refused and its message names the exact bd command line and the fix, so the failure is visible and can be repaired. A failed `bd close` of a parent does not refuse the tick: atm_bd.close_parents (REQ-ABD-0060) skips that parent and the cron reports the skip, naming the command, in its cron-output, so one bad bead never stops the tick.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a forced failure of the `bd list -l phase-<phase> --all -n 0 --json` read in a tick, the lite cron's reply is refused, and its message contains the full bd command line and the text "Run `<cmd>` in the repo; check bd is on PATH and the phase beads db opens.", where `<cmd>` is that command line.

### Dependencies

**Related:**

- REQ-ABL-0044
- REQ-ABD-0060

### Implementation Notes

Source: arch-ai's ruling of 11 Dec 2026 (option b), citing Rand Lee's rule of 10 Dec 2026 (19:09) that cron failures must be visible and never passed through silently. First implemented in PR #206. Tested by plugins/atm-bd-lite/tests/test_cron.py test_bd_read_failure_is_refused.

Amended 2026-12-18 (version 0.2.0) for Rand Lee's cron ruling of 18 Dec 2026, fix bead abd-phase-d.9.d9-r6-fix (PR #498): the tick's only bd read is the one phase `bd list` (REQ-ABL-0044); its BdError is a CronFailure that plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py returns as the refused result. A failed parent `bd close` is now a skip that atm_bd.cron_collect.close_parents returns and the cron reports as cron-output.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004