# Requirement: The assignment pass does not cap agents in the profile's uncapped set

**Status:** Deprecated  
**Version:** 0.4.0  
**Created:** 2026-12-04  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  

---

## REQ-ABD-0034: The assignment pass does not cap agents in the profile's uncapped set

**Status:** Deprecated  

### Requirement Statement

Retired 2026-12-05: this record no longer binds. Rand Lee, 5 Dec 2026, relayed by hex-lead and ab-lead (abd-1ua.76): the cap of REQ-ABD-0030 is 2 times each agent's roster task limit, so no profile names an uncapped set and no role is exempt. The statements below are kept for history only.

**MUST statements:**

- The uncapped set of the atm-bd-lite profile MUST be exactly the role `qa`.

**MUST NOT statements:**

- The cap of 2 open tasks of REQ-ABD-0030 MUST NOT apply to an uncapped agent.

### Rationale

Some roles, such as the quality agent, take many short tasks at once; holding them to 2 open tasks would queue their work behind the cron cycle. Which roles are exempt depends on the profile, so each profile names its own set and the assignment pass reads it.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a test profile whose uncapped set is `{r}`, an agent of role `r` with 2 open tasks and 3 assignable beads gets `atm task assign` for all 3 beads.
- [ ] With the same profile, an agent of another role with 2 open tasks gets no `atm task assign`.
- [ ] A test profile that names no uncapped set caps every agent at 2 open tasks.
- [ ] The atm-bd-lite profile's uncapped set is `{qa}`.

### Dependencies

**Related:**

- REQ-ABD-0030
- REQ-ABL-0029

### Implementation Notes

Source: Rand Lee, 3 Dec 2026 18:38, relayed by arch-ab: a profile names roles whose agents are exempt from the 2-open-task cap of REQ-ABD-0030; lite's set is {quality-mgr}. Version 0.3.0 (Rand Lee, 4 Dec 2026 16:38, relayed by arch-ab 16:45, bead abd-zse): the role is the roster type in the atm roster. `atm members --json` gives each member's type (lead, dev, qa, architect or publisher), and the quality-mgr role has type `qa` (on the atm-bd team, `ab-quality` is type `qa`). So lite's uncapped set is {qa}, keyed on the atm roster type: cron reads each agent's type from `atm members --json` and checks the cap by that type. This is a new record because REQ-ABD-0030 already holds 2 statements.
