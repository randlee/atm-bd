# Requirement: Task-close hook stays within 100 lines

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABL-0010: Task-close hook stays within 100 lines

**Status:** Draft  

### Requirement Statement

Definitions: The atm-bd-lite task-close hook is the hook the atm-bd-lite profile registers to run on task close. Its source file is the one file that holds that hook's source code. A line is one newline-terminated line of that file, as counted by `wc -l`.

**MUST statements:**

- The atm-bd-lite task-close hook source file MUST contain at most 100 lines.

### Rationale

A line limit keeps the close hook small; the limit of 100 lines is the starting value stated for the close hook.

### Success Criteria

**Acceptance Criteria:**

- [ ] Counting the lines of the atm-bd-lite task-close hook source file gives a number less than or equal to 100.

### Implementation Notes

Source: anchor ANC-005 (summary A1b) in docs/plans/atm-bd-shared-tool/anchors.json, statement "The close hook of an atm-bd profile must not exceed 100 lines.", quote "start w/ 100 for cron, 100 for close hook." Deterministic check: count the lines in the atm-bd-lite task-close hook source file; the count must be <= 100. The file path is TBD: the migration path is not yet established.