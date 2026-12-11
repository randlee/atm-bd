# Requirement: atm_bd.close_parents closes finished parents of the profile's close_types

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-11  
**Last Updated:** 2026-12-11  
**Owner:** Rand Lee  

---

## REQ-ABD-0060: atm_bd.close_parents closes finished parents of the profile's close_types

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each call of close_parents MUST close every closable parent of its phase.
- When a bd command that close_parents runs fails, close_parents MUST raise a CronFailure whose message names that bd command and its fix.

### Rationale

Rand Lee ruled that auto-close is one function in atm-bd, not code each profile copies, so every profile's cron closes finished parents the same way. The profile, not the function, names which bead types may close automatically; a parent with an assignee is left to that assignee. A failed bd call is raised, not skipped, so the cron failure is visible to the lead.

### Success Criteria

**Acceptance Criteria:**

- [ ] A parent whose bead type is listed in close_types, with no assignee and every child closed, is closed by close_parents.
- [ ] A parent whose bead type is not listed in close_types stays open after close_parents, even when every child is closed.
- [ ] A parent with an assignee stays open after close_parents, even when every child is closed.
- [ ] A parent with an open child stays open after close_parents.
- [ ] In nested parents whose leaves are all closed, close_parents closes the inner parent and then the outer parent in the same call.
- [ ] When a bd command fails, close_parents raises CronFailure whose message contains the bd command line and the text "Run `<cmd>` in the repo; check bd is on PATH and the phase beads db opens.", where `<cmd>` is that command line.

### Dependencies

**Related:**

- REQ-ABL-0041
- REQ-ABL-0044
- REQ-ABL-0045

### Implementation Notes

Source: Rand Lee's rulings of 11 Dec 2026 (09:28 PT): auto-close closes only parents with no assignee and only bead types the plugin lists, read from close_types; the stage-label and land-CI rules were "overspecing"; (09:31 PT): "This should be a single function in atm-bd, not everyone copy redundant code." Rand Lee's rule of 10 Dec 2026 (19:09): cron failures must be visible. Implemented in PR #206 at crates/atm-bd-types/python/atm_bd/cron_collect.py:28-65: close_types read 29-30, failed bd call raised as CronFailure 32-42, phase bd list 44, closable parent test 51-59, bottom-up close 50-65. The lite cron calls it at plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py:30; lite's profile.toml sets close_types = ["molecule", "task"].

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004