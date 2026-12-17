# Requirement: task.assign takes task phase ownership from the bead parent chain

**Status:** Superseded  
**Version:** 0.2.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-12-17  
**Owner:** Rand Lee  

---

## REQ-ABL-0003: task.assign takes task phase ownership from the bead parent chain

**Status:** Superseded  

Superseded by REQ-ABD-0089. The approved phase-d hook-router design selects the phase from the template and checks bead metadata; it supersedes the parent-chain rule and the prohibition on non-structural sources. Owner ruling relayed by arch-hex, message `01MA1Z1Y6392ZBSADYKYEN9D7P`.

### Requirement Statement

Definitions: A bead's parent chain is its parent bead, that bead's parent, and so on. The parent chain reaches a root when the root bead occurs in it. The owning phase of a task is the phase the task belongs to; it is taken from a source when that source decides which phase that is. A non-structural source is any source other than the bead parent chain, such as a task prefix, a `phase-<x>` label, or hook registration order.

**MUST statements:**

- The task.assign hook MUST take a task's owning phase from the phase whose root its bead's parent chain reaches.

**MUST NOT statements:**

- The owning phase of a task MUST NOT be taken from a non-structural source.

### Rationale

Ownership comes from data. A `phase-<x>` label is a copy that can be missing or stale; the parent is structure, so the parent chain is the one source of truth. Registration order and prefixes do not record which phase owns a task. The ownership check is made on assignment only; the close hook does not make it (REQ-ABL-0013).

### Success Criteria

**Acceptance Criteria:**

- [ ] Assigning a task whose bead's parent chain reaches the root named in a phase file: the task.assign hook takes that phase as the task's owning phase.
- [ ] Assigning a task whose bead carries a `phase-<x>` label but whose parent chain does not reach that phase's root: the task.assign hook does not take that phase as the task's owning phase.
- [ ] Changing hook registration order does not change the owning phase the task.assign hook takes for any task.

### Implementation Notes

Source: `~/.config/atm/share/atm-bd/hook-ownership-plan.md`, statement 3 ("Ownership comes from data, never from a prefix or from registration order. A task belongs to a phase when its bead's parent chain reaches the root named in that phase's file.") and answer (a) (parent chain, not the phase label). No anchor id applies to this record. Ruling (Rand, 2 Dec 11:20, relayed by arch-ai): "the assignee/ownership check belongs to task.assign only; remove the close-path ownership check." The statement is scoped to the task.assign hook by that ruling.
