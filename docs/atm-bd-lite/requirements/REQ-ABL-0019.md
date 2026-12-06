# Requirement: Phase end disables the hook scripts that phase start registered

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  

---

## REQ-ABL-0019: Phase end disables the hook scripts that phase start registered

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Phase end MUST disable every profile hook script that phase start registered for the phase's team.

### Rationale

Registrations are keyed by team and phase (REQ-ABL-0018), so one left active keeps running against a stopped phase. Phase start registers no cron, so phase end has none to end.

### Success Criteria

**Acceptance Criteria:**

- [ ] After `atm-bd start --phase <x>` and then `atm-bd stop --phase <x>`, `atm hook list` shows the `task.close`, `task.assign` and `task.start` hooks of phase `<x>` under the phase file's `team` inactive.

### Dependencies

**Related:**

- REQ-ABL-0018

### Implementation Notes

Version 0.2.0: Rand Lee, 5 Dec 2026 16:00: no cron; ab-lead (abd-1ua.67): phase end disables the three hook scripts that start registered. Amended 2026-12-02: phase end is `atm-bd stop --phase` (abd-kof, Rand approved 11:35; ADR-ABD-0001; design atm-bd-start-stop-design-1135.md, stop steps 1-2). abd-vjw folds into it. Source: bead abd-vjw (2 Dec 2026), ADR-068 D5 in atm-core (registrations keyed (team, phase, hook)), ADR-069 (cron keyed (team, phase, name)), and the atm-dev team-lead findings of 2 Dec quoted in the bead: there is no global hook.
