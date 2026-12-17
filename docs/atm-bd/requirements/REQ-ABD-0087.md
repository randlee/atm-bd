# Requirement: Untyped hook calls and phase isolation

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-17  
**Owner:** Rand Lee  

---

## REQ-ABD-0087: Untyped hook calls and phase isolation

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- When an untyped call has a task ID starting with a running phase root, the router MUST return a REQUEST_INVALID refusal with the remedy "use the template for this stage".
- When an untyped call has a task ID that does not start with a running phase root, the router MUST return not-applicable.
- For an untyped call, the router MUST perform no Beads read.
- For an untyped call, the router MUST not dispatch to a route.

### Rationale

Untyped calls must not bypass the checks applied to templated phase work, while unrelated work remains unaffected.

### Success Criteria

A controlled untyped request under a running phase root is refused with the specified remedy; another request returns not-applicable. Neither request reads Beads or dispatches a route.