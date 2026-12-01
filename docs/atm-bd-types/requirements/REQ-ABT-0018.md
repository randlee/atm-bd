# Requirement: Bead parent id

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-01  
**Owner:** Rand Lee  

---

## REQ-ABT-0018: Bead parent id

**Status:** Draft  

### Requirement Statement

Definitions: Bead is the atm-bd-types bead type. BeadStore is the hook port for bead reads and guarded writes. A show read is one BeadStore `show` call for one bead id. `parent_id` is a Bead field that holds the id of the bead's parent as bd already records it, or None when the bead has no parent.

**MUST statements:**

- Bead MUST carry `parent_id` as a field.
- A show read MUST fill the returned Bead's `parent_id` without a second read of that bead.

### Rationale

A bead's parent is part of the bead, so it is data on the Bead rather than a method, and reading it costs no more than one read per bead.

### Success Criteria

**Acceptance Criteria:**

- [ ] A Bead returned by a show read for a bead with a parent has `parent_id` equal to that parent's id, and the store made one read for that bead.
- [ ] A Bead returned by a show read for a bead without a parent has `parent_id` None.

### Implementation Notes

From ab-lead-step3-rulings.md, Step 3 ruling (a): `Bead` gains `parent_id: str | None`, a field, not a method. Owner ruling (Rand Lee): the `Bead` wrapper exposes the parent bd already records, as read by `show`; no change to bd. Anchor: none.