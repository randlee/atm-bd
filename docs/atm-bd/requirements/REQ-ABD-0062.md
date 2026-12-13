# Requirement: Profile upgrade reports implementation override

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-12  
**Last Updated:** 2026-12-12  
**Owner:** Rand Lee  

---

## REQ-ABD-0062: Profile upgrade reports implementation override

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When `atm-bd install` upgrades a profile whose `.atm-bd/<profile>/<profile>.toml` supplies an `implementation` value, it MUST report that setting as an override.

### Rationale

The upgrade output names the repository's implementation override. Source: A5, ANC-095.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given `.atm-bd/example/example.toml` with `implementation = "example_override:ExampleProfile"`, upgrading reports `example_override:ExampleProfile` as an override.
