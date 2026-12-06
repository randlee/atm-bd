# Requirement: Phase start registers the profile's hook scripts and starts its cron for the phase's team

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  

---

## REQ-ABL-0018: Phase start registers the profile's hook scripts and starts its cron for the phase's team

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Phase start MUST register every profile hook script for the phase's team.
- Phase start MUST start the profile cron for the phase's team.

### Rationale

ATM keys a hook registration by team, phase and hook, so there is no global hook: a team with no registration of its own never runs the hooks. The hook scripts come from the profile, so the phase file names only the profile, as `profile = "<name>"` in its `[plugin]` table. Registering with the repository root as the working directory lets each hook find its phase file (REQ-ABL-0020).

### Success Criteria

**Acceptance Criteria:**

- [ ] With a phase file whose `[plugin]` table holds `profile = "<name>"` and which lists no hook and no cron, `atm-bd start --phase <x>` leaves `atm hook list` showing the `task.close`, `task.assign` and `task.start` hooks of that profile active under the phase file's `team` and phase `<x>`.
- [ ] After `atm-bd start --phase <x>`, `atm cron list` shows the cron of the profile for phase `<x>` under the phase file's `team`.
- [ ] Each registration phase start makes has the repository root as its cwd.

### Dependencies

**Related:**

- REQ-ABL-0019
- REQ-ABL-0020
- REQ-ABD-0036

### Implementation Notes

Version 0.3.0: abd-1ua.71: "no cron" was not Rand Lee's ruling (ab-lead, 5 Dec 2026); the phase cron follows Rand Lee's locked cron design (cron-design.html). The three hook scripts, the cron and the `[plugin] profile` key are from the atm-bd extensibility design (locked 5 Dec 2026 15:33 PT). This replaces registering the hooks and crons that the phase file lists. Amended 2026-12-02: phase start is `atm-bd start --phase` (abd-kof, Rand approved 11:35; ADR-ABD-0001; design atm-bd-start-stop-design-1135.md, step 7). abd-vjw folds into it. Source: bead abd-vjw (2 Dec 2026), ADR-068 D5 in atm-core (registrations keyed (team, phase, hook)), ADR-069 (cron keyed (team, phase, name)), and the atm-dev team-lead findings of 2 Dec quoted in the bead: there is no global hook.
