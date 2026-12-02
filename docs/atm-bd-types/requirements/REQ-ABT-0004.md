# Requirement: Select the findings close transition

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABT-0004: Select the findings close transition

**Status:** Draft  

### Requirement Statement

Definitions: A quality-assurance close request is a completed close request for a bead whose stage is Qa. A findings verdict is a valid parsed verdict whose verdict value is FINDINGS. CloseTransition::select is the Rust function that selects a close transition from a hook request and a bead. QaFindings is a variant of the CloseTransition enum.

**MUST statements:**

- When a quality-assurance close request has a findings verdict, CloseTransition::select MUST return QaFindings.

### Rationale

The close transition identifies the path for handling reported findings.

### Success Criteria

**Acceptance Criteria:**

- [ ] A completed close request for stage Qa with a valid FINDINGS verdict selects QaFindings.

### Implementation Notes

This record describes the selector implemented in atm-bd-types 0.4.0. The fixture hook performs the subsequent findings and target checks.
