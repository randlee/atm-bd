# Requirement: QA close needs a verdict on the stack layer head

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-01  
**Owner:** Rand Lee  

---

## REQ-ABL-0016: QA close needs a verdict on the stack layer head

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- The close hook MUST answer refused for a qa task close that carries no QA verdict.
- The close hook MUST answer refused with QA_NOT_ON_STACK for a qa task close whose QA verdict sha differs from the stack layer head.

### Rationale

A QA close records what was checked; a verdict on any other commit than the layer under review checks the wrong code.

### Success Criteria

**Acceptance Criteria:**

- [ ] A qa task close with no QA verdict is refused.
- [ ] A qa task close whose QA verdict sha is not the stack layer head is refused with QA_NOT_ON_STACK.

### Implementation Notes

Source: owner ruling (Rand), relayed by the coordinator on 2026-12-01 for docs/abl-close-rand-rules. Unchanged behaviour, now recorded.

Status note: Rand's 2026-12-05 12:58 ruling (abd-ye4.66) requires QA and LAND task closes to refuse while phase beads remain open. The QA verdict obligations above remain draft requirements and are not yet enforced by the Lite close hook.
