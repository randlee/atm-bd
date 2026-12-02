# Requirement: One task-close hook decides

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABL-0001: One task-close hook decides

**Status:** Draft  

### Requirement Statement

Definitions: Each task-close hook gives one answer per task close.

**MUST statements:**

- For each task close, at most one registered task-close hook MUST give an answer other than not-applicable.

### Rationale

Both hooks can be registered while only the applicable hook takes part in a close, so registration order does not decide a close.

### Success Criteria

**Acceptance Criteria:**

- [ ] With two task-close hooks registered for two phases, closing a task of either phase yields an answer other than not-applicable from at most one hook.

### Implementation Notes

Source: hook-ownership-plan.md statement 1. Anchor id: none.
