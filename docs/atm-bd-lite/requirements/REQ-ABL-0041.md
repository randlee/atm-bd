# Requirement: The lite cron closes a finished parent after a fresh read

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABL-0041: The lite cron closes a finished parent after a fresh read

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- For each lite finished parent, the lite cron MUST read the bead and its children from bd before it closes the bead.
- When that read shows the lite finished parent not closed, with no assignee and with at least one child, all closed, the lite cron MUST close the bead with `bd close`.

### Rationale

The cache can be stale, so the cron confirms with bd before it closes, and a parent that gained an assignee or an open child is left alone. Closing a finished parent unblocks the beads it blocks in the same tick.

### Success Criteria

**Acceptance Criteria:**

- [ ] For a parent with one closed child in the cache and in bd, a tick runs `bd show`, then `bd list --parent`, then `bd close` for the parent.
- [ ] For a parent whose cache children are closed but whose bd read shows an open child or an assignee, a tick runs no `bd close` for it.
- [ ] When `bd close` of one parent fails, the tick still assigns dispatchable beads and reports the skipped parent in cron-output.

### Dependencies

**Related:**

- REQ-ABL-0027
- REQ-ABL-0039
- REQ-ABD-0030
- REQ-ABD-0031

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026 (10:57), relayed by arch-ai: the lite dispatcher assigns each ready bead to its named assignee with the bead's template and metadata as vars, caps by roster max_tasks (missing or malformed is 1, cap 2 x max_tasks), and closes parents whose children are all closed after a re-read; it takes no base_commit from a stack and reads no stack. Rehomed from REQ-ABD-0030. Implemented at plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py:56-95: lite finished parent test 60-68, read 72-75, re-check 76-82, close 83-91, per-bead skip 92-95.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004