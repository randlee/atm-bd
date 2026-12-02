# Requirement: Dev and fix close requires the base branch

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-01  
**Owner:** Rand Lee  

---

## REQ-ABL-0015: Dev and fix close requires the base branch

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- For a dev or fix task close whose bead names a base branch, the close hook MUST answer refused with BRANCH_MISSING_BASE unless the work branch contains that base branch.
- The fix of a refused answer with BRANCH_MISSING_BASE MUST tell the closing agent to rebase the work branch onto the base branch.

### Rationale

Work that lacks its minimum branch would land without changes it depends on. Stack-layer recording for dev and fix closes is unchanged.

### Success Criteria

**Acceptance Criteria:**

- [ ] A dev close whose bead names base branch `B` and whose work branch does not contain `B` is refused with BRANCH_MISSING_BASE.
- [ ] The same close after rebasing the work branch onto `B` is not refused with BRANCH_MISSING_BASE.
- [ ] The fix of that refusal names rebasing the work branch onto `B`.

### Implementation Notes

Source: owner ruling (Rand), relayed by the coordinator on 2026-12-01 for docs/abl-close-rand-rules. Error id BRANCH_MISSING_BASE approved by ab-lead.