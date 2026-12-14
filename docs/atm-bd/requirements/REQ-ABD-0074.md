# Requirement: Leave local files and quality-policy files untouched

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0074: Leave local files and quality-policy files untouched

**Status:** Draft  

### Requirement Statement

**MUST NOT statements:**

- atm-bd install MUST NOT touch a file whose name contains `.local.`.
- atm-bd install MUST NOT write a repository’s `quality-policy.md`.

### Rationale

The filename exclusion comes from ANC-125. The separate repository-file exclusion comes from ANC-127.

### Success Criteria

- [ ] After `atm-bd install`, a file whose name contains `.local.` is not created, changed, or deleted.
- [ ] After `atm-bd install`, the repository’s `quality-policy.md` is unchanged if present and remains absent if it was absent.