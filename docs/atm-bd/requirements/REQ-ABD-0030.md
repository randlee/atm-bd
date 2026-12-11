# Requirement: One assignment pass assigns every assignable bead for any profile

**Status:** Deprecated  
**Version:** 0.9.1  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0030: One assignment pass assigns every assignable bead for any profile

**Status:** Deprecated  

### Requirement Statement

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by arch-ai): records describe the one implementation that compiles; there is no shared assignment pass. The compiled lite dispatcher implements the assignment rules as REQ-ABL-0039, REQ-ABL-0040 and REQ-ABL-0042, and the parent close as REQ-ABL-0041; base_commit (from a stack or the poured base), any stack read, worktree_path, phase_lead and the configuration Report are not implemented by any profile, and the remaining statements are not rehomed. The statements below are kept for history.

**MUST statements:**

- The assignment pass MUST return the `atm task assign` that the profile's assignment builder builds for each assignable bead whose assignee is below its cap.
- The assignment pass MUST assign each agent's assignable beads in bd ready order.
- For every assignment, the shared assignment pass MUST set `phase_lead` to the identity used as the `atm task assign` caller.
- For every assignment, the shared assignment pass MUST set `worktree_path` to the bead's `worktree` metadata value.
- For every assignment of a bead in a stack, the shared assignment pass MUST set `base_commit` to the head commit of the stack's current top layer.
- For every assignment of a bead outside a stack, the shared assignment pass MUST set `base_commit` to the bead's poured base commit.
- A cached bead MUST expose its `worktree` metadata value to the assignment builder.
- If an assignable bead lacks a required assignment value, the assignment pass MUST return a configuration Report for that bead.
- If an assignable bead lacks a required assignment value, the assignment pass MUST continue processing other beads in the same tick.

**MUST NOT statements:**

- The assignment pass MUST NOT assign a bead that is not under the phase epic.

### Rationale

A profile without a cron of its own, such as an extension profile in sc-runtime phase-g, leaves its tasks unassigned, so the assignment rule lives in atm_bd where any profile's cron entry can call it. The rule itself does not depend on the profile; only how one assignment is built does (which template, which vars), so the profile supplies that through its assignment builder. An agent's cap is 2 times its roster task limit, so an agent starts its next task as soon as it closes one; an agent with a roster task limit of 1 that holds only 1 open task still gets a second, or it would idle for a whole cron cycle after finishing. The roster sets the limit per agent, so an agent that takes several short tasks at once, such as a quality agent with a limit of 3, queues up to 6 without a role exemption. Assigning in priority order puts the most urgent work first in each agent's queue. Reading only the bd cache and the ATM task list, with one list() call, keeps the pass inside ATM's 30 s cron limit when one live bd call can take 20 to 30 s.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a test profile whose assignment builder returns template `t-test` and vars `{"k": "v"}`, the `atm task assign` the assignment pass returns for an assignable bead carries template `t-test` and vars `{"k": "v"}`.
- [ ] With a test profile whose assignment builder returns a Report for one assignable bead and nothing for another, the assignment pass returns that Report and no `atm task assign` for either bead, and neither counts toward its assignee's open tasks.
- [ ] The lite cron and a test profile's cron entry each call the same assignment pass and each get `atm task assign` for an assignable bead of their phase.
- [ ] When a cron pass closes the only blocker of a bead, the commands the assignment pass returns include `atm task assign` for that bead.
- [ ] An open bead whose blockers were all closed before the pass and that has no open ATM task gets `atm task assign` from the assignment pass.
- [ ] A bead that is still blocked by an open bead, or that already has an open ATM task, gets no `atm task assign` from the assignment pass.
- [ ] An open, ready bead with only a `COMPLETE` ATM task gets `atm task assign` from the assignment pass.
- [ ] For an agent with a roster task limit of 1, 0 open tasks and 3 assignable beads, the assignment pass assigns the 2 beads of highest priority, in priority order, and leaves the third.
- [ ] For an agent with a roster task limit of 1, 1 open task and 2 assignable beads, the assignment pass assigns the higher-priority bead.
- [ ] For an agent with a roster task limit of 1 and 2 open tasks, the assignment pass assigns none of its beads.
- [ ] For an agent with a roster task limit of 3, 1 open task and 7 assignable beads, the assignment pass assigns the 5 beads of highest priority and leaves the other 2.
- [ ] For an agent the roster gives no task limit, and for every agent when the roster cannot be read, the assignment pass assigns until the agent holds 2 open tasks.
- [ ] When the Cache adapter's list() returns two assignable beads of one agent with the lower-priority bead first, the assignment pass assigns the higher-priority bead first; of two beads of equal priority it assigns the one with the lower id first.
- [ ] For an agent with a roster task limit of 1, 1 task in progress, 1 task in state `ASSIGNED` and 1 assignable bead, the assignment pass assigns none of its beads.
- [ ] For an agent with 1 task in state `COMPLETE` and 1 assignable bead, the assignment pass assigns that bead.
- [ ] A ready bead that the assignment builder accepts and that has no assignee makes the assignment pass return `Report cron:params:<id> "bead has no assignee"` for that bead, and no `atm task assign` for it.
- [ ] Run the assignment pass with bd on PATH replaced by a wrapper that logs its calls and verify the wrapper logs no call.
- [ ] Run one cron run that calls the close pass and then the assignment pass against a Cache adapter that counts its calls, and verify list() is called exactly once and the assignment pass uses the beads that call returned.
- [ ] When the close pass reports that the close of a bead's only blocker failed (refused or raced), the assignment pass returns no `atm task assign` for that bead.
- [ ] A bead with no assignee for which the assignment builder returns nothing gets no `atm task assign` and no `Report cron:params:<id>` from the assignment pass.
- [ ] An open, unblocked bead with no open ATM task that is not under the phase epic gets no `atm task assign` and no Report.
- [ ] With one assignable bead for which the assignment builder returns a Report and a second assignable bead, the assignment pass returns that Report and the second bead's `atm task assign`.
- [ ] When the Cache adapter's list() is refused, the run returns the Report `cron:read`, closes no bead and returns no `atm task assign`.
- [ ] An assignment from any profile includes `phase_lead` equal to the identity used as the `atm task assign` caller.
- [ ] An assignment for a bead with `worktree` metadata includes the same value as `worktree_path` in its template variables.
- [ ] For a bead in a stack, `base_commit` equals the head commit of that stack's current top layer when the assignment is built.
- [ ] For a bead outside a stack, `base_commit` equals the bead's poured base commit.
- [ ] A cached bead row with `metadata.worktree` exposes that string as `CachedBead.worktree`.
- [ ] When one assignable bead lacks `worktree` or base metadata, that bead receives a configuration Report and the same tick still returns an assignment for a later valid bead.

### Dependencies

**Related:**

- REQ-ABD-0031
- REQ-ABL-0027
- REQ-ABL-0028
- REQ-ABL-0031

### Implementation Notes

Rand Lee, 5 Dec 2026, relayed by ab-lead (abd-1ua.74): cron considers only beads under the phase epic. Version note (abd-1ua.74): follows Rand Lee's cron design (cron-design.html, locked), section 2. Source: Rand Lee, 3 Dec 2026 18:00, relayed by arch-ai: sc-runtime phase-g, a phase of an extension profile, has no cron, so its task assignment does not move unattended; make the Q32 assignment pass profile-agnostic in atm_bd, with the profile supplying how each assignment is built, reading only the bd cache plus the ATM task list, and callable from any profile's cron entry. The rule is Q32 (Rand Lee, 3 Dec 2026 15:42): "cron assigns every ready bead to the agent named in the bead, up to 2 queued tasks per agent; don't skip an agent that has only 1 task (otherwise it waits a whole cron cycle after finishing); per agent, assign in priority order." Ruling, Rand 18:09 via arch-ai 18:32: the cap counts every open task the agent has in `atm task list`, in progress plus assigned, and the pass assigns while that count is below 2. Ruling, Rand Lee, 5 Dec 2026 15:37, verbatim: "assigned + active >= 2": a capped agent gets no new assignment while its ATM tasks in state `ASSIGNED` plus those in state `ACTIVE` number 2 or more; a task in state `COMPLETE` does not count, and a task without a bead does count. This replaces Q31, which counted only tasks in state `ASSIGNED` and is not the rule (version 0.5.1). Version 0.4.0 renames queued tasks to open tasks and counts tasks in progress. The criteria for a bead with only a `COMPLETE` ATM task and for a bead with no assignee come from QA on PR #53. The Report key `cron:params:<id>` replaces lite's `lite-cron:params:<id>`. Scope from hex-lead (an extension profile is the consumer), relayed by the coordinator: the assignment builder may decline a bead by returning a Report or nothing; that extension uses this to skip qa beads (no template yet) and subtask beads and to keep its per-crate in-progress rule (REQ-HXB-0001). The parent close is shared too, in REQ-ABD-0031. QA on PR #62, accepted by the coordinator: one run calls list() once; the close pass returns which closes succeeded and the assignment pass uses the same beads, so only a succeeded close unblocks a bead; the assignment pass asks the builder before the no-assignee check, so a declined bead gets no report. Version 0.7.0 (Rand Lee, 5 Dec 2026, relayed by hex-lead and ab-lead, abd-1ua.76): the cap is 2 times the agent's max open tasks, and max open comes from the roster limit ("set by roster limit"): a dev with limit 1 has cap 2, qa and sanity with limit 3 have cap 6. The roster task limit is `max_tasks` in `atm members --json`, set with `atm teams update-member --max-tasks`; an agent with none has limit 1, and a roster that cannot be read gives every agent limit 1 and never stops the pass. This replaces the flat cap of 2 and the uncapped set of REQ-ABD-0034, which is retired. The cache's list() is not sorted, so the pass sorts by priority, then id. Version 0.5.0 (QA on PR #67, accepted by the coordinator): the cap applies only to capped agents, those whose role is not in the profile's uncapped set (REQ-ABD-0034), and an assignable bead excludes a held bead (REQ-ABD-0032). This record moves the rule out of REQ-ABL-0029, which keeps only lite's stage-to-template map, the QA review target and the LAND CI gate (REQ-ABL-0031).

Version 0.9.0 records the abd-1ua.84 QA correction: the shared pass chooses stack-top head or poured base commit, adds cached worktree and base commit to each assignment, and reports missing values for that bead without stopping the tick.

### Related Documents

**Requirements:**

- REQ-ABD-0008
- REQ-ABL-0029

**Architecture Decisions:**

- ADR-ABD-0004
