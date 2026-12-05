# Requirement: Phase end disables the phase's hooks and cron for the phase's team

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0019: Phase end disables the phase's hooks and cron for the phase's team

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Phase end MUST disable the phase's hooks for the phase's team.
- Phase end MUST end the phase's cron for the phase's team.

### Rationale

Registrations and crons are keyed by team and phase (REQ-ABL-0018), so one left active keeps running against a stopped phase.

### Success Criteria

**Acceptance Criteria:**

- [ ] After `atm-bd stop --phase <x>`, `atm hook list` shows every hook of phase `<x>` under the phase file's `team` inactive.
- [ ] After `atm-bd stop --phase <x>`, `atm cron list` shows no running cron of phase `<x>` under the phase file's `team`.

### Dependencies

**Related:**

- REQ-ABL-0018

### Implementation Notes

Amended 2026-12-02: phase end is `atm-bd stop --phase` (abd-kof, Rand approved 11:35; ADR-ABD-0001; design atm-bd-start-stop-design-1135.md, stop steps 1-2). abd-vjw folds into it. Source: bead abd-vjw (2 Dec 2026), ADR-068 D5 in atm-core (registrations keyed (team, phase, hook)), ADR-069 (cron keyed (team, phase, name)), and the atm-dev team-lead findings of 2 Dec quoted in the bead: there is no global hook.
