# Requirement: Repository profile implementation override

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-12  
**Last Updated:** 2026-12-12  
**Owner:** Rand Lee  

---

## REQ-ABD-0061: Repository profile implementation override

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When `.atm-bd/<profile>/<profile>.toml` specifies `implementation = "<module>:<Class>"`, atm-bd MUST construct that class instead of the entry point class, including when the module is committed under `.atm-bd/<profile>/`.

### Rationale

A repository can select its own implementation for a profile. Source: ANC-093 and ANC-094; A5 in the file re-organization plan.

### Success Criteria

**Acceptance Criteria:**

- [ ] A scratch repository with `implementation` naming a committed subclass under `.atm-bd/<profile>/` constructs that subclass instead of the profile entry point class.
