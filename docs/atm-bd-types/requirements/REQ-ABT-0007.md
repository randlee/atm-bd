# Requirement: Assignment transition selection

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABT-0007: Assignment transition selection

**Status:** Draft  

### Requirement Statement

Definitions: An assignment transition is one of the `AssignTransition` values `AssignSame`, `Assign`, `AssignClosed`, or `AssignNotReady`. `AssignTransition::select` is the function that selects an assignment transition from a status, an optional existing assignee, and a requested assignee. Assignment selection table: `Closed` maps to `AssignClosed`; `Blocked` and `Deferred` map to `AssignNotReady`; `Open` and `InProgress` map to `AssignSame` when the existing assignee equals the requested assignee, and to `Assign` otherwise.

**MUST statements:**

- `AssignTransition::select` MUST return the transition specified by the assignment selection table for its status, existing assignee, and requested assignee inputs.

### Rationale

Assignment callers need a deterministic selection based on the bead's status and current assignee.

### Success Criteria

**Acceptance Criteria:**

- [ ] Tests exercise every row of the assignment selection table and compare the returned transition with its specified value.

### Implementation Notes

Current 0.4.0 behavior. Stage is a closed work-kind enum; redesign target: variable template sets / phase lifecycle.
