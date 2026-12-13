# Requirement: Phase queries exclude anchor beads

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-12  
**Last Updated:** 2026-12-12  
**Owner:** Rand Lee  

---

## REQ-ABT-0028: Phase queries exclude anchor beads

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- A `bd` query for a phase's bead set MUST select a bead only if it is labeled with that phase and is not labeled `anchor`.

### Rationale

The phase query selects phase work while excluding anchors. Source: ANC-144.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given beads labeled with the requested phase, including one also labeled `anchor`, a `bd` query for that phase's beads excludes the one with `anchor`.
- [ ] Given a bead without the requested phase label, a `bd` query for that phase's beads excludes it.
