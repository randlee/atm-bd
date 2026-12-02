# Requirement: Hook decides only for its declared profiles

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0004: Hook decides only for its declared profiles

**Status:** Draft  

### Requirement Statement

Definitions: The owning phase file of a task is, for the task.assign hook, the phase file whose root bead the task's bead parent chain reaches; for the close hook, it is the phase file of the phase named by the bead's metadata key `phase`. The declared profiles of a hook are the one or more profiles the hook declares it serves.

**MUST statements:**

- A hook MUST answer `not-applicable` for a task unless the profile of the task's owning phase file is a declared profile of the hook.
- The task.assign hook MUST write the owning phase to the bead's metadata key `phase`.

### Rationale

Two phases in the same repository can use different hooks, so each hook decides only for phases that run a profile it was created for.

### Success Criteria

**Acceptance Criteria:**

- [ ] A test with two phases in one repository whose phase files carry different `profile` values shows that each hook answers `not-applicable` for a task close in the phase whose `profile` it does not declare.
- [ ] A test with a phase file that has no `profile` key shows that every hook answers not-applicable for a task close in that phase.
- [ ] After the task.assign hook assigns a task, the task's bead has the metadata key `phase` whose value is the task's owning phase.

### Implementation Notes

Source: `~/.config/atm/share/atm-bd/lite-migration-ab-lead.md`, "Common contract (both hooks)" item 1, and anchor ANC-003 (summary A7) in `docs/plans/atm-bd-shared-tool/anchors.json`: "the phase hook must identify that the current phase is running the profile(s) it is created for."

This record supersedes hook-ownership-plan statement 4 and absorbs the dropped REQ-ABL-0005 (Rand, 2026-11-30 15:29 PT: "No profile=no hook"). It also follows `lite-migration-ab-lead.md` "Common contract (both hooks)" item 2.

Ruling (ab-lead, 2 Dec, on PR #31): the close hook takes the task's phase from the bead's metadata key `phase`, which the task.assign hook writes when it resolves ownership (Rand, 1 Dec: phase must come from the bead, not the session); the parent-chain definition of owning phase applies only to task.assign. Ruling (ab-lead, 2 Dec, on PR #31): the task.assign hook's write of the owning phase to the bead's metadata key `phase` is this record's second statement, on the same sources. This follows Rand, 2 Dec 11:20 (relayed by arch-ai): "the assignee/ownership check belongs to task.assign only; remove the close-path ownership check."

The term "declared profiles" comes from `hook-ownership-plan.md` statement 3 ("A hook serves a phase when that file's `profile` is one the hook declares") and the ANC-003 quote "the profile(s) it is created for", which allows more than one profile.
