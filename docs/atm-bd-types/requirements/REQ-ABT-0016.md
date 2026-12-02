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

Definitions: The generated Python stubs are the checked-in atm_bd_types.pyi and atm_bd_core.pyi files generated from the Rust declarations in src/python/stub.rs. Approved contract snapshots are the corresponding files in tests/fixtures/contract.

**MUST statements:**

- The generated Python stubs MUST match their approved contract snapshots.

### Rationale

The checked-in stubs expose the approved contract to Python consumers.

### Success Criteria

**Acceptance Criteria:**

- [ ] The atm_bd_types stub matches its snapshot byte for byte.
- [ ] The atm_bd_core stub matches its snapshot after blank lines and leading or trailing whitespace are removed, and their parsed Python syntax trees match.
- [ ] Generating both stubs from the Rust bindings produces the checked-in files.

### Implementation Notes

Source: crates/atm-bd-types/tests/fixtures/contract/README.md and tests/python/test_stubs.py.
