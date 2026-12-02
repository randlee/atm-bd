# Requirement: Phase config parser is pure

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABT-0024: Phase config parser is pure

**Status:** Draft  

### Requirement Statement

**MUST NOT statements:**

- The phase config parser MUST NOT start a process.

### Rationale

The Rust side of atm-bd start is pure functions reached through the wheel; the bd, git and atm calls belong to the shared Python module.

### Success Criteria

**Acceptance Criteria:**

- [ ] Run the phase config parser tests in an environment with no PATH and verify they pass.
- [ ] Review the atm-bd-types source of the phase config parser and verify it does not use std::process.

### Dependencies

**Related:**

- REQ-ABT-0023

### Implementation Notes

Source: bead abd-kof, design approved by Rand 2 Dec 2026 11:35 (atm-bd-start-stop-design-1135.md).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0001
