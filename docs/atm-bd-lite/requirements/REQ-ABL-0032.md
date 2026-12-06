# Requirement: The lite cron launches no agent

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-04  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  

---

## REQ-ABL-0032: The lite cron launches no agent

**Status:** Draft  

### Requirement Statement

**MUST NOT statements:**

- The lite cron MUST NOT start a new agent process.

### Rationale

Lite runs with the agents already on the team; launching agents is left to the team's own tooling. The cron assigns a bead to the agent the bead names and checks no team membership before assigning (cron-design.html, sections 2 and 3; abd-1ua.74, as #149 builds it).

### Success Criteria

**Acceptance Criteria:**

- [ ] A lite cron pass, run with the process launcher replaced by one that logs its calls, logs no call.

### Dependencies

**Related:**

- REQ-ABL-0029
- REQ-ABD-0030

### Implementation Notes

Source: arch-ab, 3 Dec 2026 14:57: lite assigns to the team's current devs and never launches agents. Version 0.2.0 (QA on PR #67): "current devs" means the agents currently on the phase's team roster, of any role, since lite also assigns qa and land beads (REQ-ABL-0029); it is not limited to role dev.