# Requirement: Untyped hook calls and phase isolation

**Status:** Approved  
**Version:** 1.1.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-18  
**Owner:** Rand Lee  

---

## REQ-ABD-0087: Untyped hook calls and phase isolation

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- When a hook request has no matching route row, the router MUST return not-applicable.

### Rationale

An untyped call has no template type, so it has no matching route row; the shared router adds no refusal of its own.

### Success Criteria

A controlled untyped request, and a typed request whose hook and template type have no route row, each return not-applicable.

### Related Documents

Amendment 2026-12-18: Rand Lee's 2026-12-18 router ruling (fix bead abd-phase-d.8.d8-r5-fix; ADR-ABD-0010 version 1.1.0) removes the refusal of untyped running-phase task IDs and the untyped-call Beads-read and dispatch rules.