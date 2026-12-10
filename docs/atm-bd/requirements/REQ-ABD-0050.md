# Requirement: Compiler does not execute hooks or read tests

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0050: Compiler does not execute hooks or read tests

**Status:** Draft  

### Requirement Statement

**MUST NOT statements:**

- `atm-bd compile <profile>` MUST NOT run hooks.
- `atm-bd compile <profile>` MUST NOT read tests.

### Rationale

The compiler uses static profile inputs without executing hooks or reading tests.

### Success Criteria

**Acceptance Criteria:**

- [ ] Compile a profile with hooks that record execution; verify that none runs.
- [ ] Compile a profile with test files instrumented to record reads; verify that none is read.

### Dependencies

**Related:**

- REQ-ABD-0040

### Implementation Notes

Source: Rand's bead `abd-l7i`, input (3): “never runs hooks, reads tests”.

### Related Documents

**Requirements:**

- REQ-ABD-0040
