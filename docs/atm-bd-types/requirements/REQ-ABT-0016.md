# Requirement: Generated Python stub contract parity

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABT-0016: Generated Python stub contract parity

**Status:** Draft  

### Requirement Statement

Definitions: The generated Python stub is the checked-in atm_bd_types.pyi file generated from the Rust declarations in src/python/stub.rs. Its approved contract snapshot is tests/fixtures/contract/atm_bd_types.pyi.

**MUST statements:**

- The generated Python stub MUST match its approved contract snapshot.

### Rationale

The checked-in stubs expose the approved contract to Python consumers.

### Success Criteria

**Acceptance Criteria:**

- [ ] The atm_bd_types stub matches its snapshot byte for byte.
- [ ] Generating the stub from the Rust bindings produces the checked-in file.

### Implementation Notes

Source: crates/atm-bd-types/tests/fixtures/contract/README.md and tests/python/test_stubs.py.
