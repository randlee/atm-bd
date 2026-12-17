# Requirement: Route model validation refusals

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-17  
**Owner:** Rand Lee  

---

## REQ-ABD-0088: Route model validation refusals

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- When a selected route’s validation model rejects its template variables, the core router MUST return a REQUEST_INVALID refusal identifying the invalid field and its remedy.

### Rationale

The caller needs the invalid field and its remedy to correct the request.

### Success Criteria

**Acceptance Criteria:**

- [ ] Send a typed request whose selected route model rejects a field and check that the refusal identifies REQUEST_INVALID, the field and its remedy.
