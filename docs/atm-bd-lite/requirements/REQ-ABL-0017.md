# Requirement: QA findings are poured before the QA close

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-01  
**Owner:** Rand Lee  

---

## REQ-ABL-0017: QA findings are poured before the QA close

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- The close hook MUST answer refused with FINDINGS_NOT_POURED for a qa task close that lists a finding with no poured finding bead.

### Rationale

Findings that exist only in a verdict are lost when the task closes; requiring the beads first keeps them in the sprint or phase.

### Success Criteria

**Acceptance Criteria:**

- [ ] A qa close listing a finding with no bead is refused with FINDINGS_NOT_POURED.
- [ ] A qa close listing a blocking finding whose bead exists but does not block the sprint bead is refused with FINDINGS_NOT_POURED.
- [ ] A qa close whose every listed finding has a poured finding bead is not refused with FINDINGS_NOT_POURED.

### Implementation Notes

Source: owner ruling (Rand), relayed by the coordinator on 2026-12-01 for docs/abl-close-rand-rules. Unchanged behaviour, now recorded.

Status note: This draft conflicts with current lite behaviour: QA/LAND closes pass through without these refusals. It is pending Rand's F2/F3 decision in abd-ye4.65 and is not settled.
