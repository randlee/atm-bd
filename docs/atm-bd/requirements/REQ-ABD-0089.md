# Requirement: Hook registration phase isolation

**Status:** Approved  
**Version:** 1.1.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-18  
**Owner:** Rand Lee  

---

## REQ-ABD-0089: Hook registration phase isolation

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- When the template phase differs from the registration phase, the router MUST return `not-applicable`.

### Rationale

Each registered phase judges only requests belonging to that phase, and profiles need not handle every template type.

### Success Criteria

- Exercise registrations for two different phases using the same typed request and observe `not-applicable` from the registration with the other phase.

### Related Documents

Amendment 2026-12-18: Rand Lee's 2026-12-18 router ruling (fix bead abd-phase-d.8.d8-r5-fix; ADR-ABD-0010 version 1.1.0) removes the task-bead phase-root gate and the wildcard route.