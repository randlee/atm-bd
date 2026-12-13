# Requirement: Bead lists use the shared interface

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-12  
**Last Updated:** 2026-12-12  
**Owner:** Rand Lee  

---

## REQ-ABT-0029: Bead lists use the shared interface

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Every `bd list` call in atm-bd or any profile MUST go through the shared function in `atm_bd/bd.py`.

### Rationale

A single shared function owns `bd list` calls across atm-bd and its profiles (ANC-145).

### Success Criteria

**Acceptance Criteria:**

- [ ] Each `bd list` call in atm-bd and its profiles passes through the shared function in `atm_bd/bd.py`.
- [ ] No other code in atm-bd or its profiles invokes `bd list` directly.
