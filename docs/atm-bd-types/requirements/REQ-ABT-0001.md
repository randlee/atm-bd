# Requirement: Give-back transition selection

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-12-05
**Owner:** Rand Lee  

---

## REQ-ABT-0001: Give-back transition selection

**Status:** Draft  

### Requirement Statement

Definitions: A bead is a work item. A give-back transition returns a task without completing its work. CloseTransition::select is a function that selects a close transition from a request outcome and a bead stage. A bead stage is the bead's stage label, represented by Dev, Fix, Qa, Review, Land, Stack or Other. A close request outcome is the Outcome value of a close operation: Completed, Refused or Cancelled.

**MUST statements:**

- When a close request has outcome refused or cancelled, CloseTransition::select MUST return GiveBack for any bead stage.

### Rationale

Refused and cancelled tasks follow the give-back path regardless of work kind.

### Success Criteria

**Acceptance Criteria:**

- [ ] For each bead stage, selecting a close transition for a refused or cancelled request returns GiveBack.

### Implementation Notes

Review is a generic stage with wire name `review`; Lite does not use it (arch-ab, 5 Dec 2026, abd-ye4.57). Current 0.4.0 work-item stages are a closed enum. Redesign target: variable template sets / phase lifecycle.
