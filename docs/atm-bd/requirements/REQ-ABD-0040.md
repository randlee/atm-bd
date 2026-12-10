# Requirement: atm-bd compile runs the alignment compiler on a profile

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-08  
**Last Updated:** 2026-12-08  
**Owner:** Rand Lee  

---

## REQ-ABD-0040: atm-bd compile runs the alignment compiler on a profile

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm-bd compile <profile>` MUST represent the profile as a profile graph.

**MUST NOT statements:**

- `atm-bd compile <profile>` MUST NOT treat prose as evidence of a transaction.

### Rationale

The profile graph describes the work in a profile through transactions that can be traced to source evidence. Prose may explain that work but does not establish a transaction.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given a profile, inspect each edge of its profile graph and verify that it represents a transaction.
- [ ] Verify that a formula step's graph edge carries its assignee, stage label and template.
- [ ] Verify that a fenced command in a template or role prompt and a task.close route can each supply a graph edge.
- [ ] Verify that fenced `atm task assign --template` and `atm task close --template` commands supply transaction evidence.
- [ ] Add prose describing a transaction without a supporting transaction; verify that it creates no graph edge.

### Dependencies

**Related:**

- REQ-ABD-0036
- REQ-ABD-0038

### Implementation Notes

Source: Rand's profile-graph and transaction evidence direction, relayed in bead `abd-l7i`, inputs (1) and (2): “profile is a graph; every edge a transaction: formula step (assignee, stage label, template), fenced command in a template or role prompt, or task.close route. Nouns = agents/roles; verbs = task templates, hooks, cron; things = bead types, close messages, pours.” “Assign/close are fenced 'atm task assign --template' / 'atm task close --template'; prose is not evidence.” The earlier alignment-compiler obligations were replaced by that direction.

### Related Documents

**Requirements:**

- REQ-ABD-0036
- REQ-ABD-0038
