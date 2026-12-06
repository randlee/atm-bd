# Requirement: task.assign and task.start apply only to tasks of their repository

**Status:** Draft
**Version:** 0.3.0
**Created:** 2026-12-02
**Last Updated:** 2026-12-06
**Owner:** Rand Lee

---

## REQ-ABL-0020: task.assign and task.start apply only to tasks of their repository

**Status:** Draft

### Requirement Statement

- The lite task.assign and task.start hooks MUST answer not-applicable when the task's bead is not in the bead database of their working directory.
- The lite task.assign and task.start hooks MUST answer not-applicable when the working directory has no phase file for the task's phase.

### Rationale

Hooks are registered per team and phase, so one team working in two repositories can send a task from either repository to hooks registered in both. Only the repository holding the task's bead may handle it.

### Success Criteria

- [ ] A task.assign or task.start request whose bead is missing from the local repository answers not-applicable.
- [ ] A task.assign or task.start request whose phase file is missing answers not-applicable.
- [ ] For two repositories worked by one team, a task from repository A yields not-applicable from the assign and start hooks registered with repository B as cwd.

### Dependencies

**Related:**

- REQ-ABL-0003
- REQ-ABL-0004
- REQ-ABL-0018

### Implementation Notes

Source: bead abd-vjw (2 Dec 2026): registration uses `--cwd <repo root>`, so task.assign and task.start decide applicability from the local phase file and bead database. The H8 close hook has its own narrow acceptance rule.
