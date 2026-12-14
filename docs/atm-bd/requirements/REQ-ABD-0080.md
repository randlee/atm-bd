# Requirement: Report duplicate installed paths between profiles and profile-bases

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0080: Report duplicate installed paths between profiles and profile-bases

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Lint reports a provided file path that appears in both a profile and its profile-base, or in two profiles.

### Rationale

The A6 plan requires lint to identify the same provided path across a profile and its profile-base, or across two profiles (ANC-055).

### Success Criteria

- Create a profile and its profile-base that provide the same path; run lint and verify the report names the path.
- Create two profiles that provide the same path; run lint and verify the report names the path.
