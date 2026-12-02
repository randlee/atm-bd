# Requirement: Close hook writes no phase or task state to a file

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABL-0009: Close hook writes no phase or task state to a file

**Status:** Draft  

### Requirement Statement

Definitions: Phase state: any record of which beads a phase has, their status, their order, or their assignees. Task state: any record of an ATM task's assignee or status. Both live only in beads and in ATM. The close hook reads them on each call and keeps no copy between calls.

**MUST NOT statements:**

- The close hook MUST NOT write phase state to a file.
- The close hook MUST NOT write task state to a file.

### Rationale

Tracking state in files is a recipient for overcomplication.

### Success Criteria

**Acceptance Criteria:**

- [ ] Closing a task through the close hook creates or modifies no file that holds phase state.
- [ ] Closing a task through the close hook creates or modifies no file that holds task state.

### Implementation Notes

Source: anchor ANC-002 (summary A3), docs/plans/atm-bd-shared-tool/anchors.json.
