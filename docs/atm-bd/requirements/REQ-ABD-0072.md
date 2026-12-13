# Requirement: Record checksums for installed formula and template files

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0072: Record checksums for installed formula and template files

**Status:** Draft  

### Requirement Statement

Installed formula and template files have recorded checksums.

**MUST statements:**

- `atm-bd install` MUST record a checksum for each formula or template file it writes under `.atm-bd/`.

### Rationale

This requirement captures the A2 checksum obligation: a checksum entry makes a change to an installed formula or template file detectable on a later install. Source: ANC-057.

### Success Criteria

- For a run of `atm-bd install`, verify that each formula or template file it writes under `.atm-bd/` has a corresponding checksum entry.
