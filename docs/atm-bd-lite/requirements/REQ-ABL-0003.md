# Requirement: Task phase ownership comes from the bead parent chain

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABL-0003: Task phase ownership comes from the bead parent chain

**Status:** Draft  

### Requirement Statement

Definitions: A bead's parent chain is its parent bead, that bead's parent, and so on. The parent chain reaches a root when the root bead occurs in it. The owning phase of a task is the phase the task belongs to; it is taken from a source when that source decides which phase that is. A non-structural source is any source other than the bead parent chain, such as a task prefix, a `phase-<x>` label, or hook registration order.

**MUST statements:**

- A task MUST belong to a phase when its bead's parent chain reaches the root named in that phase's file.

**MUST NOT statements:**

- The owning phase of a task MUST NOT be taken from a non-structural source.

### Rationale

Ownership comes from data. A `phase-<x>` label is a copy that can be missing or stale; the parent is structure, so the parent chain is the one source of truth. Registration order and prefixes do not record which phase owns a task.

### Success Criteria

**Acceptance Criteria:**

- [ ] A task whose bead's parent chain reaches the root named in a phase file belongs to that phase.
- [ ] A task whose bead carries a `phase-<x>` label but whose parent chain does not reach that phase's root does not belong to that phase.
- [ ] Changing hook registration order does not change the owning phase of any task.

### Implementation Notes

Source: `~/.config/atm/share/atm-bd/hook-ownership-plan.md`, statement 3 ("Ownership comes from data, never from a prefix or from registration order. A task belongs to a phase when its bead's parent chain reaches the root named in that phase's file.") and answer (a) (parent chain, not the phase label). No anchor id applies to this record.