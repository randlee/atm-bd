# Requirement: The lite cron passes the bead's metadata as template values

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABL-0042: The lite cron passes the bead's metadata as template values

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each task.assign action of the lite cron MUST give every bead metadata key of its bead as an explicit template value.
- Each task.assign action of the lite cron MUST include task_id, set to the bead's id, in its explicit template values.

### Rationale

The pour records what each template needs in the bead's metadata, so passing it unchanged lets the template read it without a per-template table in the cron.

### Success Criteria

**Acceptance Criteria:**

- [ ] For a dispatchable bead with metadata {"k": "v", "worktree": "/w"}, the task.assign action's explicit template values include k = v and worktree = /w.
- [ ] For a dispatchable bead with no metadata, the task.assign action's explicit template values hold only task_id and assigned_by (and provider for templates/dev.xml.j2).
- [ ] For a dispatchable bead with id abd-x1, the task.assign action's explicit template values include task_id = abd-x1.

### Dependencies

**Related:**

- REQ-ABL-0039
- REQ-ABL-0029
- REQ-ABL-0043
- REQ-ABD-0030

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026 (10:57), relayed by arch-ai: the lite dispatcher assigns each ready bead to its named assignee with the bead's template and metadata as vars, caps by roster max_tasks (missing or malformed is 1, cap 2 x max_tasks), and closes parents whose children are all closed after a re-read; it takes no base_commit from a stack and reads no stack. Rehomed from REQ-ABD-0030. Implemented in PR #206 in atm_bd.cron_collect.assign_actions at crates/atm-bd-types/python/atm_bd/cron_collect.py:117-119 (metadata, then task_id and assigned_by, then the lite cron's extra values: for templates/dev.xml.j2, provider, at plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py:36-43) and crates/atm-bd-types/python/atm_bd/cron_collect.py:127 (explicit_values). The task_id statement is implemented at crates/atm-bd-types/python/atm_bd/cron_collect.py:117 and, with REQ-ABL-0043, supersedes REQ-ABL-0029 statements 3-11.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004