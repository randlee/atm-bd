# Requirement: Lint allows identical shared copies across profiles and reports owned-path conflicts

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-14  
**Owner:** Rand Lee  

---

## REQ-ABD-0080: Lint allows identical shared copies across profiles and reports owned-path conflicts

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When a shared path of every installed profile that writes it has copies that are not byte-identical, `atm-bd lint` MUST fail with a message naming the path and those profiles.
- When a profile-owned path of one installed profile is also written by another installed profile, `atm-bd lint` MUST fail with a message naming the path and both profiles.

**MUST NOT statements:**

- `atm-bd lint` MUST NOT report a path written by two or more installed profiles when the path is a shared path of every one of them and all its copies are byte-identical.

### Rationale

Rand ruled on 2026-12-15 that two profiles writing the same path must occur for shared files and skills, so lint can no longer treat every repeated path as an error. A shared copy is safe only when every copy is identical; a difference means mismatched versions, and the remedy is to reinstall matching versions. A path one profile owns is not meant to be written by another, so an overlap there stays a conflict. Version 0.1.0 reported every path provided by a profile and its profile-base, or by two profiles (ANC-055); this version replaces that rule.

### Success Criteria

**Acceptance Criteria:**

- [ ] Install two profiles that both list the same path in `[atm-bd.shared].files` with identical content; run `atm-bd lint` and verify it reports nothing for that path.
- [ ] Install a profile whose profile-base provides a path that another profile lists as shared, with identical content; run `atm-bd lint` and verify it reports nothing for that path.
- [ ] Change one shared copy so the copies differ; run `atm-bd lint` and verify it fails naming the path and both profiles.
- [ ] Install a profile that owns a path and another profile that also writes that path; run `atm-bd lint` and verify it fails naming the path and both profiles.