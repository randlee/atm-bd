# Requirement: The lite cron assigns every assignable bead to its assignee

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  

---

## REQ-ABL-0029: The lite cron assigns every assignable bead to its assignee

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- In each cron pass, the lite cron MUST run `atm task assign` for each assignable bead whose assignee holds fewer than 2 queued tasks.
- The lite cron MUST assign each agent's assignable beads in bead priority order.


### Rationale

Closing a bead can unblock the next bead; assigning every assignable bead in the same cron pass, not only the beads that pass released, starts the next work without waiting for another run and picks up beads a failed earlier pass left unassigned. A queue of 2 tasks per agent lets an agent start its next task as soon as it closes one; an agent that holds only 1 queued task still gets a second, or it would idle for a whole cron cycle after finishing. Assigning in priority order puts the most urgent work first in each agent's queue.

### Success Criteria

**Acceptance Criteria:**

- [ ] When a cron pass closes the only blocker of a bead, the commands that cron pass returns include `atm task assign` for that bead.
- [ ] An open bead whose blockers were all closed before the pass and that has no open ATM task gets `atm task assign` from the cron pass.
- [ ] A bead that is still blocked by an open bead, or that already has an open ATM task, gets no `atm task assign` from the cron pass.
- [ ] An open, ready bead with only a `COMPLETE` ATM task gets `atm task assign` from the cron pass.
- [ ] For an agent with 0 queued tasks and 3 assignable beads, the cron pass assigns the 2 beads of highest priority, in priority order, and leaves the third.
- [ ] For an agent with 1 queued task and 2 assignable beads, the cron pass assigns the higher-priority bead.
- [ ] For an agent with 2 queued tasks, the cron pass assigns none of its beads.
- [ ] A ready bead with a `stage:` label and no assignee makes the cron pass return `Report lite-cron:params:<id> "bead has no assignee"` for that bead, and no `atm task assign` for it.

### Dependencies

**Related:**

- REQ-ABL-0027
- REQ-ABL-0008
- REQ-ABL-0031

### Implementation Notes

Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead." Ruling, Rand Lee, 3 Dec 2026 15:42 (Q32): "cron assigns every ready bead to the agent named in the bead, up to 2 queued tasks per agent; don't skip an agent that has only 1 task (otherwise it waits a whole cron cycle after finishing); per agent, assign in priority order." This replaces assigning only the beads released by the same cron pass. Queued tasks are the agent's ATM tasks in state `ASSIGNED`: ab-lead's reading of Q32, sent to arch-ai under Q31 for approval. The criteria for a bead with only a `COMPLETE` ATM task (a reopened bead) and for a bead with no assignee come from QA on PR #53 (the no-assignee criterion is the hexide R2 finding).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004
