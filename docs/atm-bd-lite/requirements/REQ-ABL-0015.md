# Requirement: Lite's verify_dev_evidence requires the base branch

**Status:** Deprecated  
**Version:** 0.3.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0015: Lite's verify_dev_evidence requires the base branch

**Status:** Deprecated  

### Requirement Statement

Retired 2026-12-02: this record no longer binds. Stack evidence is required in a fixed format and not verified (REQ-ABL-0021), so lite's verify_dev_evidence makes no git ancestry check and BRANCH_MISSING_BASE is not returned. The statements below are kept for history only.

**MUST statements:**

- For a dev or fix task close whose bead names a base branch, lite's verify_dev_evidence MUST return a refusal with BRANCH_MISSING_BASE unless the work branch contains that base branch.
- The fix of a refused answer with BRANCH_MISSING_BASE MUST tell the closing agent to rebase the work branch onto the base branch.

### Rationale

Work that lacks its minimum branch would land without changes it depends on. The check is part of lite's verify_dev_evidence (ADR-ABD-0003), the plugin's evidence check in the shared close flow. Stack-layer recording for dev and fix closes is unchanged.

### Success Criteria

**Acceptance Criteria:**

- [ ] A dev close whose bead names base branch `B` and whose work branch does not contain `B` is refused with BRANCH_MISSING_BASE.
- [ ] The same close after rebasing the work branch onto `B` is not refused with BRANCH_MISSING_BASE.
- [ ] The fix of that refusal names rebasing the work branch onto `B`.

### Implementation Notes

Source: owner ruling (Rand), relayed by the coordinator on 2026-12-01 for docs/abl-close-rand-rules. Error id BRANCH_MISSING_BASE approved by ab-lead. The check moved from the close hook to lite's verify_dev_evidence (arch-ai, 2 Dec 2026); only the subject changed.

Retired by ruling (arch-ai, 2 Dec 2026, quoting Rand 15:01 PT): "stack evidence is required in a fixed format and NOT verified, so no git ancestry check in verify_dev_evidence."
