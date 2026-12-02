# Requirement: Phase config parse and validate

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABT-0023: Phase config parse and validate

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- For a phase config whose shared fields are valid, the phase config parser MUST return the parsed phase config.
- For a phase config whose shared fields are not valid, the phase config parser MUST return the standard error.

### Rationale

atm-bd validates the shared fields once, so plugins do not validate them. The [plugin] table is the plugin's own: atm-bd passes it on as a dict without interpreting it. Returning the standard error lets the atm-bd CLI print the same message and remedy as every other atm-bd failure.

### Success Criteria

**Acceptance Criteria:**

- [ ] Parse a phase config with phase, team, plugin, hooks, cron and a [plugin] table and verify the result is a PhaseConfig holding the shared fields and a dict equal to the [plugin] table.
- [ ] Parse the same phase config with and without external_repo and verify both return a PhaseConfig.
- [ ] Parse a phase config missing team, and one with a hook missing its timeout, and verify each returns an error with an ErrorId, message and remedy.

### Dependencies

**Requires:**

- REQ-ABT-0006

**Related:**

- REQ-ABT-0024
- REQ-ABD-0001

### Implementation Notes

Source: bead abd-kof, design approved by Rand 2 Dec 2026 11:35 (atm-bd-start-stop-design-1135.md). Validation rules for external_repo beyond its being optional await abd-fht. The ErrorId names for validation failures are proposed to ab-lead (PHASE_CONFIG_INVALID); none is added by this record.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0001