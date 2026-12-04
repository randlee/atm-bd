# Requirement: The assignment pass does not cap agents in the profile's uncapped set

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-04  
**Last Updated:** 2026-12-04  
**Owner:** Rand Lee  

---

## REQ-ABD-0034: The assignment pass does not cap agents in the profile's uncapped set

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- The assignment pass MUST assign every assignable bead of an uncapped agent, however many open tasks that agent holds.
- The uncapped set of the atm-bd-lite profile MUST be exactly the role `quality-mgr`.

### Rationale

Some roles, such as quality-mgr, take many short tasks at once; holding them to 2 open tasks would queue their work behind the cron cycle. Which roles are exempt depends on the profile, so each profile names its own set and the assignment pass reads it.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a test profile whose uncapped set is `{r}`, an agent of role `r` with 2 open tasks and 3 assignable beads gets `atm task assign` for all 3 beads.
- [ ] With the same profile, an agent of another role with 2 open tasks gets no `atm task assign`.
- [ ] A test profile that names no uncapped set caps every agent at 2 open tasks.
- [ ] The atm-bd-lite profile's uncapped set is `{quality-mgr}`.

### Dependencies

**Related:**

- REQ-ABD-0030
- REQ-ABL-0029

### Implementation Notes

Source: Rand Lee, 3 Dec 2026 18:38, relayed by arch-ab: a profile names roles whose agents are exempt from the 2-open-task cap of REQ-ABD-0030; lite's set is {quality-mgr}. This is a new record because REQ-ABD-0030 already holds 2 statements.