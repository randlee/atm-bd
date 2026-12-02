# Requirement: Phase start registers the phase's hooks and cron for the phase's team

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0018: Phase start registers the phase's hooks and cron for the phase's team

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Phase start MUST register the phase's hooks for the phase's team.
- Phase start MUST start the phase's cron for the phase's team.

### Rationale

ATM keys a hook registration by team, phase and hook, and a cron by team, phase and name, so there is no global hook: a team with no registration of its own never runs the hooks or the cron. Registering with the repository root as the working directory lets each hook find its phase file (REQ-ABL-0020).

### Success Criteria

**Acceptance Criteria:**

- [ ] After `atm-bd start --phase <x>`, `atm hook list` shows every hook the phase file's `hooks` lists active under the phase file's `team` and phase `<x>`.
- [ ] After `atm-bd start --phase <x>`, `atm cron list` shows every cron the phase file's `cron` lists under the phase file's `team` and phase `<x>`.
- [ ] Each registration phase start makes has the repository root as its cwd.

### Dependencies

**Related:**

- REQ-ABL-0019
- REQ-ABL-0020

### Implementation Notes

Amended 2026-12-02: phase start is `atm-bd start --phase` (abd-kof, Rand approved 11:35; ADR-ABD-0001; design atm-bd-start-stop-design-1135.md, step 7). abd-vjw folds into it. Source: bead abd-vjw (2 Dec 2026), ADR-068 D5 in atm-core (registrations keyed (team, phase, hook)), ADR-069 (cron keyed (team, phase, name)), and the atm-dev team-lead findings of 2 Dec quoted in the bead: there is no global hook.
