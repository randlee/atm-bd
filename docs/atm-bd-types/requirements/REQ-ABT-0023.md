# Requirement: Phase config parse and validate

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  

---

## REQ-ABT-0023: Phase config parse and validate

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- For a phase config whose shared fields are valid, the phase config parser MUST return the parsed phase config.
- For a phase config whose shared fields are not valid, the phase config parser MUST return the standard error.

### Rationale

atm-bd validates the shared fields once, so plugins do not validate them. The [plugin] table is the plugin's own: atm-bd passes it on as a dict without interpreting it. Returning the standard error lets the atm-bd CLI print the same message and remedy as every other atm-bd failure. integration_branch is shared because a step every profile runs, the hot-path diff-base fallback (ADR-ABD-0003, REQ-ABD-0027), reads it; it is optional because a phase whose profile supplies a base does not need it.

### Success Criteria

**Acceptance Criteria:**

- [ ] Parse a phase config with phase, team, plugin, hooks, cron and a [plugin] table and verify the result is a PhaseConfig holding the shared fields and a dict equal to the [plugin] table without its profile key.
- [ ] Parse the same phase config with and without external_repo and verify both return a PhaseConfig.
- [ ] Parse the same phase config with integration_branch = "develop" and without integration_branch, and verify both return a PhaseConfig, the first holding the integration branch "develop" and the second none.
- [ ] Parse a phase config with integration_branch = "" and one with integration_branch = 1, and verify each returns PHASE_CONFIG_INVALID.
- [ ] Parse a phase config missing team, and one with a hook missing its timeout, and verify each returns an error with an ErrorId, message and remedy.

### Dependencies

**Requires:**

- REQ-ABT-0006

**Related:**

- REQ-ABT-0024
- REQ-ABD-0001

### Implementation Notes

Source: bead abd-kof, design approved by Rand 2 Dec 2026 11:35 (atm-bd-start-stop-design-1135.md). Validation rules for external_repo beyond its being optional await abd-fht. A validation failure is PHASE_CONFIG_INVALID (approved by ab-lead for PR #32). integration_branch: Rand Lee approved it as a shared field at 17:50 on 3 Dec 2026 (relayed by arch-ai). It keeps the name and meaning of the top-level key atm-bd-lite already documents (plugins/atm-bd-lite/SKILL.md: the phase root's integration branch in .atm-bd/phase-<phase>.toml), so lite phase files need no migration. Its type is a branch name string; it is optional, and a phase with no profile base and no integration_branch is refused at close (REQ-ABD-0027).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0001
