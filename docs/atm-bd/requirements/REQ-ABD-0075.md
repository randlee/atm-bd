# Requirement: Warn when an installed skill lacks a required repository file

**Status:** Draft  
**Version:** 0.2.0
**Created:** 2026-12-13  
**Last Updated:** 2026-12-15
**Owner:** Rand Lee  

---

## REQ-ABD-0075: Warn when an installed skill lacks a required repository file

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When `atm-bd install` installs the `atm-bd-lite` skill and the repository has no `.claude/project/quality-policy.md`, it MUST print a warning naming the missing `quality-policy.md` and the packaged reference copy as a starting point.
- A repository where `plan-hardening` is installed MUST contain `docs/architecture.md` with routing information to all records and important repository architecture information.
- When `atm-bd install` installs `plan-hardening` and the repository has no `docs/architecture.md`, it MUST print `Missing docs/architecture.md: Must be present and contain routing info to all records and important architecture info on repo.`

### Rationale

The atm-bd-lite skill requires a repository quality policy, so the missing file must be identified to the repository team (ANC-128). The packaged reference at the atm-bd-lite skill's `resources/quality-policy-reference.md` gives the repository a starting point without replacing its own policy. The architecture file is required to route readers to records and important repository architecture information (Rand, 2026-12-15). Each skill declares its own required repository files and explains why they are needed (Rand approval, abd-v9sy.3); REQ-ABD-0083 specifies the general warning.

### Success Criteria
- Install the `atm-bd-lite` skill in a repository without `.claude/project/quality-policy.md`; verify the output includes a warning naming `quality-policy.md` and the packaged reference copy.
- Verify `docs/architecture.md` exists in a repository where `plan-hardening` is installed and contains routing information to all records and important repository architecture information.
- Install `plan-hardening` in a repository without `docs/architecture.md`; verify the output includes the prescribed missing-architecture warning.
