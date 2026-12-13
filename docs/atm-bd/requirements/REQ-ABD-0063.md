# Requirement: Profile validation owns plan checks

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-12  
**Last Updated:** 2026-12-12  
**Owner:** Rand Lee  

---

## REQ-ABD-0063: Profile validation owns plan checks

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When the phase file has a top-level `root`, `CoreProfile.validate` MUST read the plan.
- When the phase file has a top-level `root`, `CoreProfile.validate` MUST run the plan checks.
- `atm-bd start` MUST call the selected implementation's `validate` method.
- `atm-bd verify --phase <x>` MUST call the selected implementation's `validate` method.

### Rationale

Keeping the plan read and checks in `CoreProfile.validate` lets an implementation override validation, including the plan read. The lite implementation retains the core checks by calling `super()` (ANC-004, ANC-006, ANC-093). The plan bead read uses the shared bd module (ANC-143, ANC-144, ANC-145).

### Success Criteria

**Acceptance Criteria:**

- [ ] A committed subclass overriding `validate` is called by both `atm-bd start` and `atm-bd verify`.
- [ ] The override can replace the plan read.
- [ ] Lite's `validate` calls `super()` and runs the core checks.

