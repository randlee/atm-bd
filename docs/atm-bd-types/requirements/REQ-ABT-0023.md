# Requirement: Phase config parse and validate

**Status:** Draft  
**Version:** 0.2.2  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  

---

## REQ-ABT-0023: Phase config parse and validate

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- For a phase config whose shared fields are valid, the phase config parser used by start MUST return the parsed phase config.
- When the phase config parser used by start receives invalid shared fields, it MUST return the standard error.
- A phase config used to start a phase MUST contain `phase-lead`.
- In a phase config used to start a phase, `phase-lead` MUST be a non-empty string.
- When start parses a phase config whose `phase-lead` is missing or empty, it MUST return PHASE_CONFIG_INVALID.
- The resulting PHASE_CONFIG_INVALID error MUST name `phase-lead`.
- The resulting PHASE_CONFIG_INVALID error MUST include the missing phase-lead remedy.
- Before starting a phase, atm-bd MUST verify that the `phase-lead` agent is a member of the configured team roster.
- When `phase-lead` is not a member of the configured team roster, atm-bd start MUST report the roster-miss diagnostic.
- Each phase consumer that needs a phase lead MUST use `phase-lead` as the phase lead's agent name.
- The legacy phase config parser used by stop and hooks MUST accept a phase config with `phase-lead` omitted.
- atm-bd stop MUST be able to deregister a phase whose legacy config omits `phase-lead`.
- Hooks MUST be able to parse a legacy phase config with `phase-lead` omitted without blocking on that missing field.

**MUST NOT statements:**

- atm-bd MUST NOT require a particular `agent_type` for the `phase-lead` agent.

### Rationale

The missing phase-lead remedy tells the user to add `phase-lead = "<agent>"` for an agent on team `<team>` to `.atm-bd/phase-<phase>.toml`, then rerun `atm-bd start --phase <phase>`. Start requires this field. Stop and hook parsing use the legacy parser so existing phase files without it remain usable: stop can deregister them, and hooks do not block on the missing field. The roster-miss diagnostic is a typed ErrorId naming the agent and team, with a remedy to add the agent to the team roster or name an agent already on it. A roster miss is a non-blocking warning; start continues. atm-bd validates the shared fields once, so plugins do not validate them. `phase-lead` names one roster member for consumers that need it; membership does not depend on the agent's `agent_type`. The [plugin] table is the plugin's own: atm-bd passes it on as a dict without interpreting it. Returning the standard error lets the atm-bd CLI print the same message and remedy as every other atm-bd failure. integration_branch is shared because a step every profile runs, the hot-path diff-base fallback (ADR-ABD-0003, REQ-ABD-0027), reads it; it is optional because a phase whose profile supplies a base does not need it.

### Success Criteria

**Acceptance Criteria:**

- [ ] Parse a phase config with phase, team, phase-lead, plugin, hooks, cron and a [plugin] table and verify the result is a PhaseConfig holding the shared fields and a dict equal to the [plugin] table without its profile key.
- [ ] Parse the same phase config with and without external_repo and verify both return a PhaseConfig.
- [ ] Parse the same phase config with integration_branch = "develop" and without integration_branch, and verify both return a PhaseConfig, the first holding the integration branch "develop" and the second none.
- [ ] Parse a phase config with integration_branch = "" and one with integration_branch = 1, and verify each returns PHASE_CONFIG_INVALID.
- [ ] Parse a phase config with a non-empty `phase-lead` and verify the returned PhaseConfig holds that agent name.
- [ ] Parse a phase config for start missing `phase-lead`, and one with an empty `phase-lead`, and verify the strict parser returns PHASE_CONFIG_INVALID naming `phase-lead` with the missing phase-lead remedy.
- [ ] Parse a legacy phase config without `phase-lead` using the stop/hooks legacy parser and verify it is accepted; verify stop deregisters the phase and hooks do not block on the missing field.
- [ ] Start a phase whose `phase-lead` is absent from the configured team roster and verify the roster-miss diagnostic has a typed ErrorId, names the agent and team, and gives the roster-miss remedy.
- [ ] Start a phase whose `phase-lead` is on the configured team roster with an agent_type other than lead and verify the roster check accepts it.
- [ ] Verify each phase consumer that needs a phase lead reads the agent name from `phase-lead`.
- [ ] Parse a phase config missing team, and one with a hook missing its timeout, and verify each returns an error with an ErrorId, message and remedy.

### Dependencies

**Requires:**

- REQ-ABT-0006

**Related:**

- REQ-ABT-0024
- REQ-ABD-0001

### Implementation Notes

Rand Lee, 4 Dec 2026 23:23, relayed by arch-ab 23:25: "Every atm-bd profile requires phase-lead (not lead role)." This applies to start; later stop/hooks behavior preserves compatibility with legacy files that omit the field. Rand Lee 18:19: validate the named agent for roster membership, not agent_type. Source: bead abd-kof, design approved by Rand 2 Dec 2026 11:35 (atm-bd-start-stop-design-1135.md). Validation rules for external_repo beyond its being optional await abd-fht. A validation failure is PHASE_CONFIG_INVALID (approved by ab-lead for PR #32). integration_branch: Rand Lee approved it as a shared field at 17:50 on 3 Dec 2026 (relayed by arch-ai). It keeps the name and meaning of the top-level key atm-bd-lite already documents (plugins/atm-bd-lite/SKILL.md: the phase root's integration branch in .atm-bd/phase-<phase>.toml), so lite phase files need no migration. Its type is a branch name string; it is optional, and a phase with no profile base and no integration_branch is refused at close (REQ-ABD-0027).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0001
