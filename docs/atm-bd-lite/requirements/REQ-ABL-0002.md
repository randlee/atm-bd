# Requirement: The four close answers mean one thing each

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABL-0002: The four close answers mean one thing each

**Status:** Draft  

### Requirement Statement

Definitions: The answers not-applicable, pass-through, refused and handled, and the term task-close hook, are defined in the linked definitions; this record adds no other term.

**MUST statements:**

- Each answer a task-close hook gives MUST have the meaning its linked definition gives it.

### Rationale

Both hooks must behave the same so they can be registered side by side; one meaning per answer lets a caller act on an answer without knowing which hook gave it.

### Success Criteria

**Acceptance Criteria:**

- [ ] A task-close hook answers not-applicable, with nothing more, for a task that is not in its phase or whose phase does not run its profile.
- [ ] A task-close hook answers pass-through for its own phase's task when it has nothing to check.
- [ ] A task-close hook that answers refused for its own phase's task leaves the task open and states what to fix.
- [ ] A task-close hook that answers handled for its own phase's task gives the commands to run.

### Implementation Notes

Source: `~/.config/atm/share/atm-bd/hook-ownership-plan.md`, statement 2 ("The four answers mean one thing each."), and `lite-migration-ab-lead.md`, "Common contract (both hooks)" item 3. No anchor id applies to this record.
