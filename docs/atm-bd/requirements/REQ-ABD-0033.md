# Requirement: The phase's cron reports a held bead to the phase lead on every tick

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-04  
**Last Updated:** 2026-12-04  
**Owner:** Rand Lee  

---

## REQ-ABD-0033: The phase's cron reports a held bead to the phase lead on every tick

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- The phase's cron MUST send the phase lead a Report per held bead per tick.
- The body of each such Report MUST be that bead's hold message.

### Rationale

A held bead stalls its wave until someone fixes the git state, so the lead is told on every tick until the fault clears; with no dedup and no state file the cron stays stateless and a missed message is repeated. The message names the fault, the fix and what to dispatch afterwards so the lead can act on it alone. The message is the same for every profile, so the framework builds it.

### Success Criteria

**Acceptance Criteria:**

- [ ] With one ready bead whose branch is not on origin, three consecutive cron ticks each send the phase lead one Report, and no state file is written.
- [ ] The Report body's first line is `Problem: wave-<X> blocked due to <reason>`, where `<X>` is the number of the bead's wave (the group of beads its profile pours together; for atm-bd-lite, a sprint, so `<X>` is the sprint number); its second line holds the instructions to fix, and its third line names the agents and tasks to dispatch once fixed.
- [ ] `<reason>` is `branch not on origin`, `worktree missing`, `merge conflict with <target> (<files>)` or `base branch missing`, one for each failed check of the git gate.
- [ ] A merge conflict reason names the target branch and the conflicting files.
- [ ] Two test profiles that differ only in their assignment builder produce byte-identical hold messages for the same held bead.
- [ ] Once the bead passes the git gate, the next tick sends no hold Report for it.

### Dependencies

**Related:**

- REQ-ABD-0032

### Implementation Notes

Source: Rand Lee, 3 Dec 2026 18:18 and 18:29: while held, the cron sends a Report to the phase lead on EVERY tick, with no dedup and no state file. The body is "Problem: wave-<X> blocked due to <reason>", then a line with the instructions to fix, then a line with the agents and tasks to dispatch once fixed. <reason> is exactly one of: branch not on origin / worktree missing / merge conflict with <target> (<files>) / base branch missing. The framework (atm_bd) computes the gate facts and builds the message; profiles add nothing. Version 0.2.0 (QA on PR #67): a wave is the group of beads a profile pours together; lite's wave is a sprint, so `<X>` is the sprint number. Open question: where atm_bd reads `<X>` from, like where it reads a bead's branch, worktree, target and base (REQ-ABD-0032), is not ruled here. Open question: which reason the message names when a bead fails more than one check is not ruled here.