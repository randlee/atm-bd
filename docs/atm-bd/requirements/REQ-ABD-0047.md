# Requirement: Compiler transaction findings and inputs

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0047: Compiler transaction findings and inputs

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm-bd compile <profile>` MUST report missing transactions.
- `atm-bd compile <profile>` MUST report evidence that something is not needed.

### Rationale

The compiler's findings identify missing transactions and evidence that something is not needed.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given a profile with a missing transaction, verify that the compiler reports the missing transaction.
- [ ] Given a profile with evidence that something is not needed, verify that the compiler reports that evidence.

### Dependencies

**Related:**

- REQ-ABD-0040

### Implementation Notes

Source: Rand's bead `abd-l7i`, input (3): “Compiler finds evidence something is not needed, reports missing transactions”.

### Related Documents

**Requirements:**

- REQ-ABD-0040
