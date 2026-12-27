# Requirement: The lite cron runs a tick on the cached rows when its bd list read fails

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-11  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABL-0045: The lite cron runs a tick on the cached rows when its bd list read fails

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When the tick's phase-scoped bd list fails and the phase bead cache file holds rows, the lite cron MUST run that tick on those cached rows.
- When the tick's phase-scoped bd list fails and the phase bead cache file holds no rows, the lite cron MUST report the failure once in that tick's output, naming the bd command and its fix.

**MUST NOT statements:**

- When the tick's phase-scoped bd list fails and the phase bead cache file holds no rows, the lite cron MUST NOT dispatch any bead in that tick.

### Rationale

One bad bead never stops cron (Rand Lee's ruling): a fail-fast refusal traps agents, so the tick is never refused for a failed read. No agent reads cron output, so an error there must not replace action: when the bd collector can return cached rows (REQ-ABD-0093, with their stale age), the tick acts on them. A claim on a stale row is still refused by `bd claim` when the bead is not ready, so stale rows cannot dispatch work out of order. With no cached rows there is nothing safe to act on, so the tick dispatches nothing and reports the failure once, naming the exact bd command line and the fix, so it is visible and can be repaired. A failed `bd close` of a parent does not stop the tick either: atm_bd.close_parents (REQ-ABD-0060) skips that parent and the cron reports the skip, naming the command, in its cron-output.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a forced failure of the `bd list -l phase-<phase> --all -n 0 --json` read in a tick and a phase bead cache file holding rows, the lite cron's tick acts on those cached rows and is not refused.
- [ ] With a forced failure of that read and no cached rows, the tick dispatches no bead, and its output contains the failure once, with the full bd command line and the text "Run `<cmd>` in the repo; check bd is on PATH and the phase beads db opens.", where `<cmd>` is that command line.

### Dependencies

**Related:**

- REQ-ABL-0044
- REQ-ABD-0060
- REQ-ABD-0093

### Implementation Notes

Source: arch-ai's ruling of 11 Dec 2026 (option b), citing Rand Lee's rule of 10 Dec 2026 (19:09) that cron failures must be visible and never passed through silently. First implemented in PR #206. Tested by plugins/atm-bd-lite/tests/test_cron.py test_bd_read_failure_is_refused.

Amended 2026-12-18 (version 0.2.0) for Rand Lee's cron ruling of 18 Dec 2026, fix bead abd-phase-d.9.d9-r6-fix (PR #498): the tick's only bd read is the one phase `bd list` (REQ-ABL-0044); its BdError is a CronFailure that plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py returned as the refused result. A failed parent `bd close` is now a skip that atm_bd.cron_collect.close_parents returns and the cron reports as cron-output.

Amended 2026-12-22 (version 0.3.0) for Rand Lee's ruling of 22 Dec 2026 (one bad bead never stops cron; REQ-ABD-0093 cached rows): the failed read no longer refuses the tick; it runs on the cached rows, or with none dispatches nothing and reports the failure once.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004
