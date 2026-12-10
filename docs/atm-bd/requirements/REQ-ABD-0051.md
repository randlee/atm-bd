# Requirement: Compiler source independence

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0051: Compiler source independence

**Status:** Draft  

### Requirement Statement

**MUST NOT statements:**

- `atm-bd compile <profile>` MUST NOT use diagrams as input.
- The compiler MUST NOT contain profile-specific words.

### Rationale

The compiler works independently of diagrams and profile-specific vocabulary.

### Success Criteria

**Acceptance Criteria:**

- [ ] Compile a profile with diagrams instrumented to record reads; verify that diagrams are not used as input.
- [ ] Inspect the compiler and verify that it contains no profile-specific words.

### Dependencies

**Related:**

- REQ-ABD-0040

### Implementation Notes

Source: Rand's bead `abd-l7i`, inputs (3) and (5): “never ... uses diagrams. No profile-specific words.”

### Related Documents

**Requirements:**

- REQ-ABD-0040
