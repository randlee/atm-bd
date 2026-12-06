# Requirement: The phase's cron holds a ready bead that fails the dispatch gate

**Status:** Deprecated  
**Version:** 0.4.0  
**Created:** 2026-12-04  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  

---

## REQ-ABD-0032: The phase's cron holds a ready bead that fails the dispatch gate

**Status:** Deprecated  

### Requirement Statement

Retired 2026-12-05 (abd-1ua.74): this record no longer binds. Rand Lee's cron design (cron-design.html, locked) has no the dispatch gate in the base pass (section 2) or in atm-bd-lite (section 3), and #149 removes it from the cron. The statements below are kept for history only.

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

Source: Rand Lee, 3 Dec 2026 18:18 and 18:29 (the dispatch gate and its hold message): the cron holds a ready bead unless its branch is on origin, its worktree exists, the branch merges cleanly into its target, and the base branch exists; the framework (atm_bd) computes the gate facts and builds the message; profiles add nothing. The hold message is REQ-ABD-0033. Version 0.2.0 (QA on PR #67): the gate applies only to beads offered for assignment; container beads (phase, sprint) and beads that already have an open task are not gated. Version 0.3.0 (Rand Lee, 4 Dec 2026 15:07, via arch-ab): the gate is renamed from git gate to dispatch gate, since it is the cron's pre-assignment check and not a commit or push hook; and a land bead is not behind it, because the stack merge is the git operation itself and land readiness is CI green (REQ-ABL-0031), so each profile names its gated kinds, the only bead kinds the gate checks, and atm-bd-lite's gated kinds are {dev, fix, qa} (re-QA on PR #67): phase, sprint, finding and land beads are never gated; the gate runs before the assignment builder (abd-908 model at 7604019). A fifth check ("restacked before review") is not added; its meaning is an open question to Rand. Open question: where atm_bd reads a bead's branch, worktree, target and base from is not ruled here. Version 0.3.1: Interim ruling (arch-ab, 4 Dec 2026 16:00, abd-ymh): atm-bd-lite's gated kinds are empty until abd-hat lands (sprint start creates and pushes each layer's branch and worktree, and the pour formula sets branch, worktree and base on dev beads), because lite's dev template has the assigned dev create the branch after assignment, so the gate would hold every new dev bead; when abd-hat lands they return to {dev, fix, qa}. The `dispatch gate` definition says so.