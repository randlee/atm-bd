# Requirement: The lite cron assigns beads through the shared assignment pass

**Status:** Deprecated  
**Version:** 0.9.1
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABL-0029: The lite cron assigns beads through the shared assignment pass

**Status:** Deprecated  

### Requirement Statement

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by the coordinator): records describe the one implementation that compiles, and no code is written to match old records. The lite cron uses no shared assignment pass or assignment builder; its assignment rules are REQ-ABL-0039, REQ-ABL-0040 and REQ-ABL-0042. Statements 3-11 (pour and dev template variables) are not rehomed. The statements below are kept for history.

**MUST statements:**

- In each cron pass, the lite cron MUST assign beads by calling the assignment pass.
- The lite cron's assignment builder MUST build each bead's template and vars as the lite assignment table gives them.
- The phase caller's template for the Lite pour MUST list `worktree_path` as a required variable.
- The phase caller's template for the Lite pour MUST list `base_commit` as a required variable.
- For each non-root bead the Lite pour emits, the template MUST set `metadata.worktree` from `worktree_path`.
- For each non-root bead the Lite pour emits, the template MUST set `metadata.base_commit` from `base_commit`.
- Lite's dev assignment template MUST list `phase_lead` as a required variable.
- Lite's dev assignment template MUST list `worktree_path` as a required variable.
- Lite's dev assignment template MUST list `base_commit` as a required variable.
- Lite's dev assignment template MUST use the supplied `worktree_path` variable as the `WORKTREE` value.
- Lite's dev assignment template MUST use the supplied `base_commit` variable as the checkout base.


### Rationale

The rule for which beads are assigned, to whom and in what order (Q32) is the same for every profile, so it lives once in atm_bd's assignment pass (REQ-ABD-0030) instead of in lite's cron. What is lite's own is how one assignment is built: which policy.toml template a bead's stage uses, and for a QA or land bead, which stack layer the review targets. The land bead's CI gate stays in REQ-ABL-0031.

### Success Criteria

**Acceptance Criteria:**

- [ ] A cron pass of a lite phase with an assignable bead returns the `atm task assign` that the assignment pass returns for that bead, and the lite cron holds no assignment rule of its own.
- [ ] An assignable bead with `stage:` label dev or fix gets `atm task assign` with the policy.toml `dev_template`; qa gets `qa_template`; land gets `land_template`.
- [ ] An assignable bead whose `stage:` label is not dev, fix, qa or land, such as a phase, sprint or finding bead, gets nothing from the lite cron's assignment builder, so the cron pass returns no `atm task assign` and no Report for it.
- [ ] An assignable bead whose stage's template is not set in policy.toml gets a Report naming that template key, and no `atm task assign`.
- [ ] An assignable qa bead gets the review target of the stack layer whose branch is the branch of the dev bead it checks: the phase file's `repo`, and that layer's PR, branch and head.
- [ ] An assignable land bead gets the review target of the top stack layer.
- [ ] An assignable qa or land bead with no recorded review layer, or a phase file with no `repo`, gets `Report lite-cron:review:<id>` and no `atm task assign`.
- [ ] The phase caller's template for the Lite pour lists `worktree_path` as a required variable.
- [ ] The phase caller's template for the Lite pour lists `base_commit` as a required variable.
- [ ] The Lite e2e pour fixture gives every non-root bead non-empty `metadata.worktree` from the required input.
- [ ] The Lite e2e pour fixture gives every non-root bead non-empty `metadata.base_commit` from the required input.
- [ ] Lite's dev assignment template's `required_variables` list contains `phase_lead`.
- [ ] Lite's dev assignment template's `required_variables` list contains `worktree_path`.
- [ ] Lite's dev assignment template's `required_variables` list contains `base_commit`.
- [ ] The rendered dev template uses its supplied `worktree_path` value as `WORKTREE` without computing the path.
- [ ] The rendered dev template uses its supplied `base_commit` value as the checkout base without computing the commit.

### Dependencies

**Related:**

- REQ-ABD-0030
- REQ-ABL-0027
- REQ-ABL-0008
- REQ-ABL-0031

### Implementation Notes

Version note (abd-1ua.74): follows Rand Lee's cron design (cron-design.html, locked), section 3. Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead." Ruling, Rand Lee, 3 Dec 2026 15:42 (Q32): "cron assigns every ready bead to the agent named in the bead, up to 2 queued tasks per agent; don't skip an agent that has only 1 task (otherwise it waits a whole cron cycle after finishing); per agent, assign in priority order." Ruling, Rand 18:09 via arch-ai 18:32: the cap counts open tasks, in progress plus assigned, replacing Q31 (queued = ASSIGNED); REQ-ABD-0030 holds it. Ruling, Rand Lee, 3 Dec 2026 18:00, relayed by arch-ai: the Q32 assignment pass becomes profile-agnostic in atm_bd (REQ-ABD-0030) so that any profile's cron, such as an extension profile's for sc-runtime phase-g, can call it; lite's cron uses it. Version 0.4.0 moves the Q32 rule and its criteria (cap of 2 open tasks, bead priority order, a bead with only a `COMPLETE` ATM task, a bead with no assignee) to REQ-ABD-0030; the no-assignee Report key `lite-cron:params:<id>` becomes `cron:params:<id>` there. Version 0.6.0 (Rand Lee, 4 Dec 2026 15:07, via arch-ab): atm-bd-lite names {dev, fix, qa} as its gated kinds, so a land bead is not behind the dispatch gate of REQ-ABD-0032. This record keeps lite's stage-to-template map, the QA review target, and the LAND CI gate by reference to REQ-ABL-0031. Version 0.6.1: Interim ruling (arch-ab, 4 Dec 2026 16:00, abd-ymh): atm-bd-lite's gated kinds are empty until abd-hat lands (sprint start creates and pushes each layer's branch and worktree, and the pour formula sets branch, worktree and base on dev beads), because lite's dev template has the assigned dev create the branch after assignment, so the gate would hold every new dev bead; when abd-hat lands they return to {dev, fix, qa}. A land bead stays ungated after abd-hat, with its CI gate unchanged.

Version 0.9.0 records Rand's ruling relayed by ab-lead (abd-1ua.84 QA): the phase repository owns the template used for Lite pours; it requires `worktree_path` and `base_commit` and writes both to every non-root bead's metadata. The dev assignment template receives those values from the shared pass.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004
