# Requirement: ready_ids excludes beads with a blocked parent or an uncleared outside blocker

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-22  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABD-0101: ready_ids excludes beads with a blocked parent or an uncleared outside blocker

**Status:** Approved  

### Requirement Statement

**MUST NOT statements:**

- `ready_ids` MUST NOT return a bead whose parent bead is blocked.
- `ready_ids` MUST NOT return a bead that has an outside blocker whose id is not in the `cleared` ids of the phase bead cache file.

### Rationale

Rand Lee, 20 Dec 2026 (docs/plans/phase-m/requirements.md, readiness rule 2): a blocked parent is the first check because a blocked parent blocks all of its children. Rand Lee, 22 Dec 2026 ("proceed w/ tracking outside blockers"; "if bd ready succeeds, we know outside blocker is not blocking"): a blocker outside the phase rows is unknown to `ready_ids`, so it blocks unless a successful `bd ready` listed the bead and the bd collector recorded the blocker as cleared (REQ-ABD-0093). This replaces the earlier rule that an unseen blocker never blocks. These rules moved here from REQ-ABD-0092, which says when `ready_ids` is used.

### Success Criteria

**Acceptance Criteria:**

- [ ] A `ready_ids` test with a blocked parent bead shows none of its children returned.
- [ ] A `ready_ids` test with a bead blocked by a bead outside the rows and an empty `cleared` list shows the bead not returned.
- [ ] The same test with that blocker's id in `cleared` shows the bead returned.

### Dependencies

**Related:**

- REQ-ABD-0092
- REQ-ABD-0093
- REQ-ABL-0044