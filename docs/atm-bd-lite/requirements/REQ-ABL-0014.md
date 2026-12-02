# Requirement: Close by a non-assignee is not refused

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0014: Close by a non-assignee is not refused

**Status:** Draft  

### Requirement Statement

**MUST NOT statements:**

- The close hook MUST NOT answer refused because the closing agent is not the assignee of the bead of a task close.

### Rationale

A lead may close a task for a team-mate. The assignee check belongs to the task.assign hook only, so the close hook neither refuses nor warns on it.

### Success Criteria

**Acceptance Criteria:**

- [ ] A lead closing a dev task assigned to another agent gets an answer other than refused, and that answer carries no warning naming the assignee.

### Implementation Notes

Source: owner ruling (Rand), relayed by the coordinator on 2026-12-01 for docs/abl-close-rand-rules. TASK_NOT_ASSIGNEE is no longer a close refusal. Ruling (Rand, 2 Dec 11:20, relayed by arch-ai): "the assignee/ownership check belongs to task.assign only; remove the close-path ownership check." The former statement that the close hook's answer carries a warning for a non-assignee close was deleted by that ruling.