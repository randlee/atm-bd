# Requirement: The phase's cron holds a ready bead that fails the git gate

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-04  
**Last Updated:** 2026-12-04  
**Owner:** Rand Lee  

---

## REQ-ABD-0032: The phase's cron holds a ready bead that fails the git gate

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- atm_bd MUST decide whether a ready bead fails the git gate, without input from the phase's profile.

**MUST NOT statements:**

- The phase's cron MUST NOT assign a ready bead that fails the git gate.

### Rationale

A bead whose branch, worktree or base is not in place, or whose branch would conflict with its target, cannot be worked or landed, so assigning it only wastes an agent's turn. The gate is the same for every profile, so the framework computes its facts once and no profile adds to them.

### Success Criteria

**Acceptance Criteria:**

- [ ] A ready bead whose branch is not on origin gets no `atm task assign` from the cron.
- [ ] A ready bead whose worktree does not exist gets no `atm task assign` from the cron.
- [ ] A ready bead whose branch does not merge cleanly into its target gets no `atm task assign` from the cron.
- [ ] A ready bead whose base branch does not exist gets no `atm task assign` from the cron.
- [ ] A ready bead that passes all four checks is assigned as REQ-ABD-0030 says.
- [ ] A container bead (phase, sprint), a bead the profile's assignment builder declines, and a bead that already has an open task are not gated: the git gate is not checked for them and no hold Report is sent.
- [ ] Two test profiles that differ only in their assignment builder hold the same ready beads for the same git state.

### Dependencies

**Related:**

- REQ-ABD-0030
- REQ-ABD-0033

### Implementation Notes

Source: Rand Lee, 3 Dec 2026 18:18 and 18:29 (the git gate and its hold message): the cron holds a ready bead unless its branch is on origin, its worktree exists, the branch merges cleanly into its target, and the base branch exists; the framework (atm_bd) computes the gate facts and builds the message; profiles add nothing. The hold message is REQ-ABD-0033. Version 0.2.0 (QA on PR #67): the gate applies only to beads the profile's assignment builder accepts for assignment; container beads (phase, sprint) and beads that already have an open task are not gated. Open question: where atm_bd reads a bead's branch, worktree, target and base from is not ruled here.