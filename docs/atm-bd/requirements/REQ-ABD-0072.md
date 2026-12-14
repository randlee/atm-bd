# Requirement: Record checksums for installed formula files

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-14  
**Owner:** Rand Lee  

---

## REQ-ABD-0072: Record checksums for installed formula files

**Status:** Draft  

### Requirement Statement

Installed formula files have recorded checksums.

**MUST statements:**

- `atm-bd install` MUST record a checksum for each formula file it writes under `.atm-bd/`.

### Rationale

This requirement captures the A2 checksum obligation: a checksum entry makes a change to an installed formula file detectable on a later install. Version 0.2.0 drops the earlier checksum for template files: under the G7 layout (REQ-ABD-0070 v0.2.0), assignment and close `.j2` templates stay only in the profile's wheel and no template file is written under `.atm-bd/`. The files install writes there are role files, formula files and `policy.toml`; role-file checksums are required by REQ-ABD-0058. Source: ANC-057. Source of the change: the G7 plan (`plan-final-reports-and-pinning.md`, "What stays copied in each harness folder"), implemented in phase rp sprint rp-3 (PR #355, merged in #361).

### Success Criteria

- For a run of `atm-bd install`, verify that each formula file it writes under `.atm-bd/` has a corresponding checksum entry.
