# Requirement: Phase start registers the lite task hooks and cron for each team

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0018: Phase start registers the lite task hooks and cron for each team

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Phase start MUST register the lite task hooks for each team that works the phase.
- Phase start MUST start the lite cron for each team that works the phase.

### Rationale

ATM keys a hook registration by team, phase and hook, and a cron by team, phase and name, so there is no global hook: a team with no registration of its own never runs the hooks or the cron. Registering with the repository root as the working directory lets each hook find its phase file (REQ-ABL-0020).

### Success Criteria

**Acceptance Criteria:**

- [ ] With a phase worked by two teams, after phase start `atm hook list` shows task.assign, task.start and task.close active for each team and that phase.
- [ ] With a phase worked by two teams, after phase start `atm cron list` shows the lite cron for each team and that phase.
- [ ] Each registration phase start makes has the repository root as its cwd.

### Dependencies

**Related:**

- REQ-ABL-0019
- REQ-ABL-0020

### Implementation Notes

Source: bead abd-vjw (2 Dec 2026), ADR-068 D5 in atm-core (registrations keyed (team, phase, hook)), ADR-069 (cron keyed (team, phase, name)), and the atm-dev team-lead findings of 2 Dec quoted in the bead: there is no global hook.