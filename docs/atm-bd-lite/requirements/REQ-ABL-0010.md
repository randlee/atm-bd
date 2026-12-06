# Requirement: Lite task-close hook and launcher stay within 100 lines

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-12-06  
**Owner:** Rand Lee  

---

## REQ-ABL-0010: Lite task-close hook and launcher stay within 100 lines

**Status:** Draft  

### Requirement Statement

Definitions: The Lite task-close hook is the implementation script the atm-bd-lite profile registers. Its launcher is the script that starts that implementation. A line is one newline-terminated line counted by `wc -l`.

**MUST statements:**

- The Lite task-close hook implementation and launcher MUST contain at most 100 lines combined.

### Rationale

The combined limit keeps the Lite close hook and its launcher small.

### Success Criteria

**Acceptance Criteria:**

- [ ] Counting both Lite task-close hook scripts gives a combined total less than or equal to 100 lines.

### Implementation Notes

Source: H8 follow-up scope, ab-lead QA correction: implementation plus launcher <= 100 lines total.
