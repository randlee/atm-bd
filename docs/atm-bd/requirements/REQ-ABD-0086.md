# Requirement: Route selection and bead applicability

**Status:** Approved  
**Version:** 1.2.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-18  
**Owner:** Rand Lee  

---

## REQ-ABD-0086: Route selection and bead applicability

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- For a typed hook request, the core router MUST select the matching hook and template type from the route table.

### Rationale

Selecting once keeps profile handlers focused on their own decisions and gives them the same phase-scoped facts.

### Related Documents

Amendment 2026-12-18: Rand Lee's 2026-12-18 router ruling (fix bead abd-phase-d.8.d8-r5-fix; ADR-ABD-0010 version 1.1.0) removes the `_` fallback row, the router's `bd show` read and its bead applicability and read-failure statements.

### Dependencies

**Related:**

- REQ-ABD-0085

### Success Criteria

A controlled request exercises matching and absent routes.