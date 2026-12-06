# Requirement: task.start refuses a non-assignee

**Status:** Draft  
**Version:** 0.4.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0014: task.start refuses a non-assignee

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When the bead's assignee is not the caller's identity, the task.start hook MUST answer refused with TASK_NOT_ASSIGNEE.

### Rationale

Only the assignee starts work on a bead, so task.start refuses any other caller. The task.close hook has no ownership check.

### Success Criteria

**Acceptance Criteria:**

- [ ] A caller whose identity is not the bead's assignee starts the task and gets refused with TASK_NOT_ASSIGNEE from the task.start hook; the assignee starting the same task is not refused with TASK_NOT_ASSIGNEE.

### Implementation Notes

Source: Rand Lee, 2 Dec 2026 11:58, relayed by ab-lead: "task.start MUST refuse TASK_NOT_ASSIGNEE unless bead.assignee == the caller's identity (caller.identity; BEADS_AGENT == ATM_IDENTITY today). Close has no owner check." The close hook's H8 rule checks the bead's closed status without checking its assignee.
