# Requirement: Close hook writes no phase or task state to a file

**Status:** Draft  
**Version:** 0.2.1  
**Created:** 2026-11-30  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABL-0009: Close hook writes no phase or task state to a file

**Status:** Draft  

### Requirement Statement

**MUST NOT statements:**

- The close hook MUST NOT write phase state to any file other than the bd collector's cache file `.atm-bd/bead-queues/phase-<phase>.beads.json`.
- The close hook MUST NOT write task state to a file.

### Rationale

Tracking state in files is a recipient for overcomplication. Phase state and task state live in beads and in ATM; the close hook reads them on each call. The one exception is the bd collector's cache file: the owner requires cron and hooks to keep the cached bd reads current (REQ-ABD-0097 sends hook bd reads through the bd collector; REQ-ABD-0093 defines its cache file).

### Success Criteria

**Acceptance Criteria:**

- [ ] Closing a task through the close hook creates or modifies no file that holds phase state, other than `.atm-bd/bead-queues/phase-<phase>.beads.json`.
- [ ] Closing a task through the close hook creates or modifies no file that holds task state.

### Implementation Notes

Source: anchor ANC-002 (summary A3), docs/plans/atm-bd-shared-tool/anchors.json.
