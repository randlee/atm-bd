# Requirement: Close by a non-assignee is allowed with a warning

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-01  
**Owner:** Rand Lee  

---

## REQ-ABL-0014: Close by a non-assignee is allowed with a warning

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When the closing agent is not the assignee of the bead of a task close, the close hook's answer MUST carry a warning.

**MUST NOT statements:**

- The close hook MUST NOT answer refused because the closing agent is not the assignee of the bead of a task close.

### Rationale

A lead may close a task for a team-mate; the warning keeps the close visible without stopping it.

### Success Criteria

**Acceptance Criteria:**

- [ ] A lead closing a dev task assigned to another agent gets an answer other than refused, and that answer carries a warning naming the assignee.

### Implementation Notes

Source: owner ruling (Rand), relayed by the coordinator on 2026-12-01 for docs/abl-close-rand-rules. TASK_NOT_ASSIGNEE is no longer a close refusal.