# Requirement: Warn when a quality-mgr workflow lacks quality-policy.md

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0075: Warn when a quality-mgr workflow lacks quality-policy.md

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When a repository whose workflow uses the `quality-mgr` role has no `quality-policy.md`, `atm-bd` MUST print a warning naming the missing `quality-policy.md`.

### Rationale

A repository quality policy is required for quality-mgr-based workflows, so the missing file must be identified to the repository team (ANC-128).

### Success Criteria
- In a repository whose workflow uses the `quality-mgr` role and has no `quality-policy.md`, verify that `atm-bd` output includes a warning naming `quality-policy.md`.
