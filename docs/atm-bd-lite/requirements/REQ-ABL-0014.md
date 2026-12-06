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

Only the assignee starts work on a bead, so task.start refuses any other caller. What a close does for a non-assignee is decided by the locked dev/fix close flow (ADR-ABD-0003), not by this record.

### Success Criteria

**Acceptance Criteria:**

- [ ] A caller whose identity is not the bead's assignee starts the task and gets refused with TASK_NOT_ASSIGNEE from the task.start hook; the assignee starting the same task is not refused with TASK_NOT_ASSIGNEE.

### Implementation Notes

Source: owner ruling (Rand), relayed by the coordinator on 2026-12-01 for docs/abl-close-rand-rules. TASK_NOT_ASSIGNEE is no longer a close refusal. Ruling (Rand, 2 Dec 11:20, relayed by arch-ai): "the assignee/ownership check belongs to task.assign only; remove the close-path ownership check." The former statement that the close hook's answer carries a warning for a non-assignee close was deleted by that ruling. Ruling (Rand, 2 Dec 11:58, relayed by ab-lead): "task.start MUST refuse TASK_NOT_ASSIGNEE unless bead.assignee == the caller's identity (caller.identity; BEADS_AGENT == ATM_IDENTITY today). Close has no owner check." The former MUST NOT statement (the close hook does not refuse a non-assignee close) is retired, superseded by the locked dev/fix close flow's 'not yours' refusal in ADR-ABD-0003 (arch-ai, 2 Dec 2026).
