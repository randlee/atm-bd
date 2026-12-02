# Requirement: Task-close hook stays within 150 lines

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-12-01  
**Owner:** Rand Lee  

---

## REQ-ABL-0010: Task-close hook stays within 150 lines

**Status:** Draft  

### Requirement Statement

Definitions: The atm-bd-lite task-close hook is the hook the atm-bd-lite profile registers to run on task close. Its source file is the one file that holds that hook's source code. A line is one newline-terminated line of that file, as counted by `wc -l`.

**MUST statements:**

- The atm-bd-lite task-close hook source file MUST contain at most 150 lines.

### Rationale

A line limit keeps the close hook small; the limit of 150 lines is the value Rand set for the close hook on 2026-12-01 ("150 is fine"), replacing the starting value of 100.

### Success Criteria

**Acceptance Criteria:**

- [ ] Counting the lines of the atm-bd-lite task-close hook source file gives a number less than or equal to 150.

### Implementation Notes

Source: anchor ANC-005 (summary A1b, version 2) in docs/plans/atm-bd-shared-tool/anchors.json, statement "The close hook of an atm-bd profile must contain at most 150 lines.", original quote "start w/ 100 for cron, 100 for close hook.", amended by Rand, 1 Dec 16:22 PT: "150 is fine". The cron script limit is unchanged. Deterministic check: count the lines in the atm-bd-lite task-close hook source file; the count must be <= 150. The file path is TBD: the migration path is not yet established.
