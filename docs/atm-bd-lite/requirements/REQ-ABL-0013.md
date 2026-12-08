# Requirement: Close hook applies only to lite-stage beads

**Status:** Superseded
**Version:** 0.2.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0013: Close hook applies only to lite-stage beads

Superseded 2026-12-06: Lite's close hook follows H8 and no longer applies the prior stage-based behavior.

**Status:** Superseded

### Requirement Statement

**MUST statements:**

- The close hook MUST answer not-applicable for a task close whose bead has no lite stage.
**MUST NOT statements:**

- The close hook MUST NOT walk the parent chain of the bead of a task close.

### Rationale

A bead outside atm-bd-lite's stages is another hook's work; answering not-applicable lets that hook decide and never blocks the close. The ownership check is made by the task.assign hook only (REQ-ABL-0003), so the close hook does not repeat it.

### Success Criteria

**Acceptance Criteria:**

- [ ] Closing a task whose bead has no `stage:` label yields not-applicable from the close hook.
- [ ] Closing a task whose bead's `stage:` label is `stack` yields not-applicable from the close hook.
- [ ] Closing a task whose bead has `stage:dev` reads no parent bead of that bead.

### Dependencies

**Related:**

- REQ-ABL-0003
- REQ-ABL-0004

### Implementation Notes

Source: owner ruling (Rand), relayed by the coordinator on 2026-12-01 for docs/abl-close-rand-rules. Replaces the former refusal of a completed close with an unknown or missing stage. Ruling (Rand, 2 Dec 11:20, relayed by arch-ai): "the assignee/ownership check belongs to task.assign only; remove the close-path ownership check." The former statement that the close hook answers not-applicable for a bead that does not belong to a lite phase was deleted by that ruling.
