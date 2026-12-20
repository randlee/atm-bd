# Requirement: The lite cron caps each agent at twice its roster max_tasks

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABL-0040: The lite cron caps each agent at twice its roster max_tasks

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When the roster max_tasks of an agent is missing or is not a positive integer, the lite cron MUST use 1 as that agent's roster max_tasks.

**MUST NOT statements:**

- The lite cron MUST NOT return a task.assign action for an agent that is not below its lite cap.

### Rationale

Two times the roster limit lets an agent start its next task as soon as it closes one, so it does not idle for a cron cycle. A missing or malformed limit must not stop a tick, so it counts as 1.

### Success Criteria

**Acceptance Criteria:**

- [ ] For an agent with max_tasks 1, no open task and 3 dispatchable beads, a tick assigns 2.
- [ ] For an agent with max_tasks 3, 1 open task and 7 dispatchable beads, a tick assigns 5.
- [ ] For an agent whose roster entry has no max_tasks, max_tasks 0, max_tasks true or max_tasks "2", and 3 dispatchable beads, a tick assigns 2.

### Dependencies

**Related:**

- REQ-ABL-0039
- REQ-ABD-0030

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026 (10:57), relayed by arch-ai: the lite dispatcher assigns each ready bead to its named assignee with the bead's template and metadata as vars, caps by roster max_tasks (missing or malformed is 1, cap 2 x max_tasks), and closes parents whose children are all closed after a re-read; it takes no base_commit from a stack and reads no stack. Rehomed from REQ-ABD-0030. Implemented in PR #206 in atm_bd.cron_collect.assign_actions at crates/atm-bd-types/python/atm_bd/cron_collect.py:84 (roster read), crates/atm-bd-types/python/atm_bd/cron_collect.py:83 and 85 (open tasks), crates/atm-bd-types/python/atm_bd/cron_collect.py:87-96 (cap 2 x max_tasks, default 1 at 89-91), crates/atm-bd-types/python/atm_bd/cron_collect.py:111-116 (cap test), crates/atm-bd-types/python/atm_bd/cron_collect.py:143 (an assignment counts at once). A roster that cannot be read raises CronFailure (crates/atm-bd-types/python/atm_bd/cron_collect.py:71-81), which the lite cron returns as a refused result (plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py:56-57).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004