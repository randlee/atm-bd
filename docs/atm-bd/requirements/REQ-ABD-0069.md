# Requirement: Store exactly one role file under its owning profile or profile-base

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0069: Store exactly one role file under its owning profile or profile-base

**Status:** Draft  

### Requirement Statement

Each role file has one repository location determined by the profile or profile-base that provides it.

**MUST statements:**

- A repository MUST contain exactly one copy of each role file at `.atm-bd/<profile>/roles/<file>` when one profile provides it, or at `.atm-bd/<profile-base>/roles/<file>` when the role file is shared through a profile-base.

### Rationale

The A2 plan assigns a role file to the profile that provides it or the profile-base that provides a shared role.

### Success Criteria

Inspect the repository tree after installation and verify exactly one role file at the profile roles path when a profile provides it, or at the profile-base roles path when a profile-base provides a shared role.
### Implementation Notes

Locked source: ANC-146, “roles: one copy, profile or base folder,” in `docs/plans/atm-bd-shared-tool/anchors.json`.
