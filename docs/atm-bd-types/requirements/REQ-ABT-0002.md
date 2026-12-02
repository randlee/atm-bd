# Requirement: Work close evidence type

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABT-0002: Work close evidence type

**Status:** Draft  

### Requirement Statement

Definitions: Evidence is the Rust enum describing the data recorded on a bead at close. Layer is the Rust struct containing an optional branch, a head commit, a pull request number and an optional base branch.

**MUST statements:**

- The Evidence::Layer variant MUST carry a Layer value.

### Rationale

Work close evidence can identify the stack ledger layer associated with the work.

### Success Criteria

**Acceptance Criteria:**

- [ ] Inspecting Evidence::Layer shows that its payload type is Layer.

### Implementation Notes

The crate declares CloseTransition::WorkClose and the layer evidence type; the hook transition and its checks are specified outside this crate.
