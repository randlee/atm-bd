# Requirement: Phase end disables the registered hook scripts and ends the phase's profile cron

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  

---

## REQ-ABL-0019: Phase end disables the registered hook scripts and ends the phase's profile cron

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Phase end MUST disable every profile hook script that phase start registered for the phase's team.
- Phase end MUST end the profile cron for the phase's team.

### Rationale

Registrations and crons are keyed by team and phase (REQ-ABL-0018), so one left active keeps running against a stopped phase.

### Success Criteria

**Acceptance Criteria:**

- [ ] After `atm-bd start --phase <x>` and then `atm-bd stop --phase <x>`, `atm hook list` shows the `task.close`, `task.assign` and `task.start` hooks of phase `<x>` under the phase file's `team` inactive.
- [ ] After `atm-bd stop --phase <x>`, `atm cron list` shows no running cron of phase `<x>` under the phase file's `team`.

### Dependencies

**Related:**

- REQ-ABL-0018

### Implementation Notes

Version 0.3.0: abd-1ua.71: "no cron" was not Rand Lee's ruling (ab-lead, 5 Dec 2026); the phase cron follows Rand Lee's locked cron design (cron-design.html). Amended 2026-12-02: phase end is `atm-bd stop --phase` (abd-kof, Rand approved 11:35; ADR-ABD-0001; design atm-bd-start-stop-design-1135.md, stop steps 1-2). abd-vjw folds into it. Source: bead abd-vjw (2 Dec 2026), ADR-068 D5 in atm-core (registrations keyed (team, phase, hook)), ADR-069 (cron keyed (team, phase, name)), and the atm-dev team-lead findings of 2 Dec quoted in the bead: there is no global hook.
