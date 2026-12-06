# Requirement: The phase's cron holds a ready bead that fails the dispatch gate

**Status:** Draft  
**Version:** 0.3.1  
**Created:** 2026-12-04  
**Last Updated:** 2026-12-04  
**Owner:** Rand Lee  

---

## REQ-ABD-0032: The phase's cron holds a ready bead that fails the dispatch gate

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- atm_bd MUST decide whether a ready bead fails the dispatch gate, without input from the phase's profile.

**MUST NOT statements:**

- The phase's cron MUST NOT assign a ready bead that fails the dispatch gate.

### Rationale

A bead whose branch, worktree or base is not in place, or whose branch would conflict with its target, cannot be worked or landed, so assigning it only wastes an agent's turn. The gate is the same for every profile, so the framework computes its facts once and no profile adds to them.

### Success Criteria

**Acceptance Criteria:**

- [ ] A ready bead whose branch is not on origin gets no `atm task assign` from the cron.
- [ ] A ready bead whose worktree does not exist gets no `atm task assign` from the cron.
- [ ] A ready bead whose branch does not merge cleanly into its target gets no `atm task assign` from the cron.
- [ ] A ready bead whose base branch does not exist gets no `atm task assign` from the cron.
- [ ] A ready bead that passes all four checks is assigned as REQ-ABD-0030 says.
- [ ] A container bead (phase, sprint) and a bead that already has an open task are not gated: the dispatch gate is not checked for them and no hold Report is sent.
- [ ] With a test profile whose gated kinds do not include a bead's kind, that ready bead is not checked by the dispatch gate and gets `atm task assign` and no hold Report even when its branch is not on origin.
- [ ] A ready atm-bd-lite finding bead whose branch is not on origin gets no hold Report.
- [ ] Two test profiles that differ only in their assignment builder hold the same ready beads for the same git state.

### Dependencies

**Related:**

- REQ-ABD-0030
- REQ-ABD-0033

### Implementation Notes

Source: Rand Lee, 3 Dec 2026 18:18 and 18:29 (the dispatch gate and its hold message): the cron holds a ready bead unless its branch is on origin, its worktree exists, the branch merges cleanly into its target, and the base branch exists; the framework (atm_bd) computes the gate facts and builds the message; profiles add nothing. The hold message is REQ-ABD-0033. Version 0.2.0 (QA on PR #67): the gate applies only to beads offered for assignment; container beads (phase, sprint) and beads that already have an open task are not gated. Version 0.3.0 (Rand Lee, 4 Dec 2026 15:07, via arch-ab): the gate is named dispatch gate because it is the cron's pre-assignment check, not a commit or push hook. Profiles that use the gate name the bead kinds it checks; phase, sprint, finding and land beads are not gated by the shared gate. A fifth check ("restacked before review") is not added; its meaning is an open question to Rand. Open question: where atm_bd reads a bead's branch, worktree, target and base from is not ruled here. Lite no longer configures a cron or a dispatch gate (abd-1ua.66).
