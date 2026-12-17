# Requirement: Validation of phase bead models

**Status:** Proposed  
**Version:** 1.0.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-17  
**Owner:** atm-bd  

---

## REQ-ABD-0083: Validation of phase bead models

**Status:** Proposed  

### Requirement Statement

**MUST statements:**

- The phase bead validator MUST reject a bead with the `stage:dev` or `stage:fix` label when its metadata lacks a signed integer `line_budget`.
- The phase bead validator MUST reject a sprint bead when its `line_budget` differs from the sum of the `line_budget` values of its children.
- The phase bead validator MUST return a refusal directing re-pouring the bead when a child of a phase root has an identifier that does not start with that phase root's identifier.

### Rationale

A frozen budget makes the planned production-line allocation checkable. Phase-bearing identifiers make moving work into a phase require a re-pour.

### Success Criteria

Validation identifies the missing or non-integer budget, an incorrect child sum, and a child identifier with the wrong phase root prefix.
