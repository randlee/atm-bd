# Requirement: Only task.start refuses a non-assignee

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0014: Only task.start refuses a non-assignee

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When the bead's assignee is not the caller's identity, the task.start hook MUST answer refused with TASK_NOT_ASSIGNEE.

**MUST NOT statements:**

- The close hook MUST NOT answer refused because the closing agent is not the assignee of the bead of a task close.

### Rationale

Only the assignee starts work on a bead, so task.start refuses any other caller. A lead may close a task for a team-mate. The assignee check belongs to the task.assign hook only, so the close hook neither refuses nor warns on it.

### Success Criteria

**Acceptance Criteria:**

- [ ] A caller whose identity is not the bead's assignee starts the task and gets refused with TASK_NOT_ASSIGNEE from the task.start hook; the assignee starting the same task is not refused with TASK_NOT_ASSIGNEE.
- [ ] A lead closing a dev task assigned to another agent gets an answer other than refused, and that answer carries no warning naming the assignee.

### Implementation Notes

Source: owner ruling (Rand), relayed by the coordinator on 2026-12-01 for docs/abl-close-rand-rules. TASK_NOT_ASSIGNEE is no longer a close refusal. Ruling (Rand, 2 Dec 11:20, relayed by arch-ai): "the assignee/ownership check belongs to task.assign only; remove the close-path ownership check." The former statement that the close hook's answer carries a warning for a non-assignee close was deleted by that ruling. Ruling (Rand, 2 Dec 11:58, relayed by ab-lead): "task.start MUST refuse TASK_NOT_ASSIGNEE unless bead.assignee == the caller's identity (caller.identity; BEADS_AGENT == ATM_IDENTITY today). Close has no owner check."
