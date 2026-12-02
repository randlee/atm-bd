# Requirement: Select a start transition from bead status

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABT-0008: Select a start transition from bead status

**Status:** Draft  

### Requirement Statement

Definitions: A bead is a tracked work item. Status is the bead status; StartTransition is the selected start transition. StartTransition::select is a function that accepts a Status and returns a StartTransition. The start transition table maps bead status Open to Start, InProgress to StartAgain, Closed to StartClosed, and both Blocked and Deferred to StartNotReady.

**MUST statements:**

- StartTransition::select MUST return the transition mapped to its status argument by the start transition table.

### Rationale

The caller can select the start transition consistently for each bead status.

### Success Criteria

**Acceptance Criteria:**

- [ ] For each status in the start transition table, calling StartTransition::select returns its mapped transition.

### Implementation Notes

The current Stage enum is closed. Redesign target: variable template sets / phase lifecycle.
