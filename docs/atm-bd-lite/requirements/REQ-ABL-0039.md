# Requirement: The lite cron assigns each dispatchable bead to its assignee

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABL-0039: The lite cron assigns each dispatchable bead to its assignee

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- For each dispatchable bead whose assignee is below its lite cap, the lite cron MUST return one task.assign action addressed to that assignee.
- Each task.assign action of the lite cron MUST carry the bead template as its Template message source.

### Rationale

The bead names who does it and how, so the cron needs no role table to dispatch. Passing the bead's metadata as template values lets each template read what the pour recorded.

### Success Criteria

**Acceptance Criteria:**

- [ ] A tick with one open, unblocked bead assigned to a1 with template templates/dev.xml.j2, and a1 holding no open task, returns one task.assign action to a1 whose Template message source names templates/dev.xml.j2.
- [ ] A bead without an assignee, a bead with an open blocker, a bead already the bead of an ASSIGNED or ACTIVE task, and a bead whose template is missing or outside the plugin directory each get no task.assign action.

### Dependencies

**Related:**

- REQ-ABL-0040
- REQ-ABL-0042
- REQ-ABL-0044
- REQ-ABL-0029
- REQ-ABL-0032
- REQ-ABD-0030

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026 (10:57), relayed by arch-ai: the lite dispatcher assigns each ready bead to its named assignee with the bead's template and metadata as vars, caps by roster max_tasks (missing or malformed is 1, cap 2 x max_tasks), and closes parents whose children are all closed after a re-read; it takes no base_commit from a stack and reads no stack. Rehomed from REQ-ABD-0030. Implemented in PR #206 by atm_bd.cron_collect.assign_actions, which the lite cron calls at plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py:45-47 with the plugin directory as template root: bd ready rows plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py:32-34, dispatchable test crates/atm-bd-types/python/atm_bd/cron_collect.py:101-116 (assignee and template 101-107, roster check 108-110, open-task test 112, cap 113-114), Template source crates/atm-bd-types/python/atm_bd/cron_collect.py:120-128 and 140, addressee crates/atm-bd-types/python/atm_bd/cron_collect.py:135, action crates/atm-bd-types/python/atm_bd/cron_collect.py:142. The template values are REQ-ABL-0042.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004