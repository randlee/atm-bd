# Requirement: The lite cron assigns as the phase lead

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABL-0043: The lite cron assigns as the phase lead

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each task.assign action of the lite cron MUST include assigned_by, set to "atm-bd-lite.cron", in its explicit template values.
- Each task.assign action of the lite cron MUST be sent as the phase lead.

### Rationale

The cron runs under the phase lead's envelope, so assigning as that caller keeps the assignment attributable to the phase lead, while assigned_by tells the template and the assignee that the cron, not a person, made the assignment.

### Success Criteria

**Acceptance Criteria:**

- [ ] For a dispatchable bead, the task.assign action's explicit template values include assigned_by = atm-bd-lite.cron.
- [ ] For a cron envelope whose caller identity is the phase lead, each task.assign action has `as` and request caller_identity equal to that identity.

### Dependencies

**Related:**

- REQ-ABL-0042
- REQ-ABL-0029

### Implementation Notes

Source: implemented in PR #206 in atm_bd.cron_collect.assign_actions at crates/atm-bd-types/python/atm_bd/cron_collect.py:117 (assigned_by, the value the lite cron passes at plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py:46), crates/atm-bd-types/python/atm_bd/cron_collect.py:129 (envelope caller identity), crates/atm-bd-types/python/atm_bd/cron_collect.py:133 (request caller_identity) and crates/atm-bd-types/python/atm_bd/cron_collect.py:142 (the action's `as`). With REQ-ABL-0042, this record supersedes REQ-ABL-0029 statements 3-11.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004
