# Requirement: Phase end disables the lite task hooks and cron for each team

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0019: Phase end disables the lite task hooks and cron for each team

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Phase end MUST disable the lite task hooks of the phase for each team that works the phase.
- Phase end MUST end the lite cron of the phase for each team that works the phase.

### Rationale

Registrations and crons are per team and phase (REQ-ABL-0018), so ending them for one team leaves the others running against a finished phase.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a phase worked by two teams, after phase end `atm hook list` shows every lite task hook of that phase inactive for each team.
- [ ] With a phase worked by two teams, after phase end `atm cron list` shows no running lite cron of that phase for either team.

### Dependencies

**Related:**

- REQ-ABL-0018

### Implementation Notes

Source: bead abd-vjw (2 Dec 2026), ADR-068 D5 in atm-core (registrations keyed (team, phase, hook)), ADR-069 (cron keyed (team, phase, name)), and the atm-dev team-lead findings of 2 Dec quoted in the bead: there is no global hook.