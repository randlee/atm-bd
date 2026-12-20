# Requirement: atm_bd.close_parents closes finished parents of the profile's close_types

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-11  
**Last Updated:** 2026-12-18  
**Owner:** Rand Lee  

---

## REQ-ABD-0060: atm_bd.close_parents closes finished parents of the profile's close_types

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each call of close_parents MUST close every closable parent among the phase rows it is given.
- When the `bd close` of a parent fails, close_parents MUST return a skip for that parent whose text names that bd command and its fix.

### Rationale

Rand Lee ruled that auto-close is one function in atm-bd, not code each profile copies, so every profile's cron closes finished parents the same way. The profile, not the function, names which bead types may close automatically; a parent with an assignee is left to that assignee. close_parents reads nothing from bd: the cron passes it the rows of its one phase read (REQ-ABL-0044), and it returns the parents it closed and its skips. A failed `bd close` is a skip, not a raised failure, so one bad parent never stops the tick; the cron reports each skip in its cron-output, so the failure is still visible to the lead.

### Success Criteria

**Acceptance Criteria:**

- [ ] A parent whose bead type is listed in close_types, with no assignee and every child closed, is closed by close_parents.
- [ ] A parent whose bead type is not listed in close_types stays open after close_parents, even when every child is closed.
- [ ] A parent with an assignee stays open after close_parents, even when every child is closed.
- [ ] A parent with an open child stays open after close_parents.
- [ ] In nested parents whose leaves are all closed, close_parents closes the inner parent and then the outer parent in the same call.
- [ ] When the `bd close` of one closable parent fails, close_parents raises nothing, still closes the other closable parent, and returns one skip whose text contains `skipped <id>:`, the bd command line and the text "Run `<cmd>` in the repo; check bd is on PATH and the phase beads db opens.", where `<id>` is that parent and `<cmd>` is that command line.

### Dependencies

**Related:**

- REQ-ABL-0041
- REQ-ABL-0044
- REQ-ABL-0045

### Implementation Notes

Source: Rand Lee's rulings of 11 Dec 2026 (09:28 PT): auto-close closes only parents with no assignee and only bead types the plugin lists, read from close_types; the stage-label and land-CI rules were "overspecing"; (09:31 PT): "This should be a single function in atm-bd, not everyone copy redundant code." Rand Lee's rule of 10 Dec 2026 (19:09): cron failures must be visible. First implemented in PR #206 in crates/atm-bd-types/python/atm_bd/cron_collect.py; the lite cron calls it from plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py; lite's profile.toml sets close_types = ["molecule", "task"].

Amended 2026-12-18 (version 0.2.0) for Rand Lee's cron ruling of 18 Dec 2026, fix bead abd-phase-d.9.d9-r6-fix (PR #498): close_parents(rows, profile_root, deadline) takes the rows of the cron's one phase `bd list` read instead of reading bd, returns (closed, errors), and turns a failed `bd close` into a skip naming the command instead of raising CronFailure; the lite cron reports the skips as cron-output. Tested by crates/atm-bd-types/tests/python/test_close_parents.py test_failed_parent_is_reported_and_other_parent_still_closes and test_expired_deadline_reports_close_and_continues.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004