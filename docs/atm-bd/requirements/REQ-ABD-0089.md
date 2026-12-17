# Requirement: Hook registration phase isolation

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-17  
**Owner:** Rand Lee  

---

## REQ-ABD-0089: Hook registration phase isolation

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- When the template phase differs from the registration phase, the router MUST return `not-applicable`.
- When the task bead identifier does not start with the phase root identifier for the template phase, the router MUST return `not-applicable`.
- When neither an exact route nor a wildcard route matches a typed request, the router MUST return `not-applicable`.

### Rationale

Each registered phase judges only requests belonging to that phase, and profiles need not handle every template type.

### Success Criteria

- Exercise registrations for two different phases using the same typed request and observe `not-applicable` from the registration with the other phase.
- Exercise a task identifier outside the template phase root and observe `not-applicable`.
- Exercise a typed request with no matching exact or wildcard route and observe `not-applicable`.