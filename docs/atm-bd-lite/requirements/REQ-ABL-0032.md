# Requirement: The lite cron assigns to the team's current devs and launches no agent

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-04  
**Last Updated:** 2026-12-04  
**Owner:** Rand Lee  

---

## REQ-ABL-0032: The lite cron assigns to the team's current devs and launches no agent

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- The lite cron MUST assign each bead only to a current dev of the phase's team.

**MUST NOT statements:**

- The lite cron MUST NOT start a new agent process.

### Rationale

Lite runs with the devs already on the team; the cron hands work to them and leaves launching agents to the team's own tooling.

### Success Criteria

**Acceptance Criteria:**

- [ ] Every `atm task assign` that a lite cron pass returns names an agent with role dev on the phase's team roster.
- [ ] A lite cron pass, run with the process launcher replaced by one that logs its calls, logs no call.

### Dependencies

**Related:**

- REQ-ABL-0029
- REQ-ABD-0030

### Implementation Notes

Source: arch-ab, 3 Dec 2026 14:57: lite assigns to the team's current devs and never launches agents.