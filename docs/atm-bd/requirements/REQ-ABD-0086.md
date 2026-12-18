# Requirement: Route selection and bead applicability

**Status:** Approved  
**Version:** 1.1.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-17  
**Owner:** Rand Lee  

---

## REQ-ABD-0086: Route selection and bead applicability

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- For a typed hook request, the core router MUST select the matching hook and template type from the route table, using the matching hook's `_` row only when there is no exact type match.
- After the selected route's model accepts the request, the core router MUST read the task's work item and every work item named by the model's `ids()` in one `bd show` call under a single deadline set before the call, except on a certified close (REQ-ABD-0085).
- When the task's work item is missing, belongs to a different phase, or lacks a stage allowed by the selected route, the core router MUST return `not-applicable`.
- When the `bd show` call fails or times out, the core router MUST return `CACHE_UNAVAILABLE`.

### Rationale

Selecting and reading once keeps profile handlers focused on their own decisions and gives them the same phase-scoped facts.

### Dependencies

**Related:**

- REQ-ABD-0085

### Success Criteria

A controlled request exercises exact, wildcard and absent routes. A fake Beads reader counts the calls and inputs and supplies each applicability case and a failure.