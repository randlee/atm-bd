# Requirement: Install profile-base resources in one shared location on install and upgrade

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-14  
**Owner:** Rand Lee  

---

## REQ-ABD-0077: Install profile-base resources in one shared location on install and upgrade

**Status:** Draft  

### Requirement Statement

The MUST statements below cover profile-base formula file placement and installation.

**MUST statements:**

- When a profile declares a profile-base, `atm-bd install` MUST write the profile-base's formula files under `.atm-bd/<profile-base>/` and not under `.atm-bd/<profile>/`.
- When `atm-bd install` installs a profile that declares a profile-base, it MUST also install that profile-base's formula files.
- After `atm-bd install` has installed two profiles that declare the same profile-base, the repository MUST contain exactly one copy of each formula file that the profile-base provides.
- `atm-bd` MUST write a profile-base whenever it installs or upgrades a profile that uses that profile-base.

### Rationale

A base's formula files belong in its repository directory, and installation writes those files whenever a profile that uses the base is installed or upgraded. The four statements restate ANC-054, ANC-058, ANC-059, and ANC-117. Version 0.2.0 drops template files from these statements: under the shipped layout the assignment and close `.j2` templates stay only in the profile's wheel and are never written into the repository, and `.atm-bd/<profile>/` or `.atm-bd/<profile-base>/` hold one copy of roles, formulas and `policy.toml`, as REQ-ABD-0070 v0.2.0 states. Source of the change: the G7 plan (`plan-final-reports-and-pinning.md`, "What stays copied in each harness folder"), implemented in phase rp sprint rp-3 (PR #355, merged in #361).

### Success Criteria

**Acceptance Criteria:**

- [ ] When a profile manifest declares a base, run `atm-bd install` and verify each formula file provided by that base exists under `.atm-bd/<profile-base>/` and not under `.atm-bd/<profile>/`.
- [ ] Run `atm-bd install` for a profile that declares a base and verify the base's formula files are written.
- [ ] Install two profiles declaring the same base and verify the repository contains exactly one copy of each formula file provided by the base.
- [ ] Install or upgrade a profile that uses a base and verify that the install or upgrade writes the base's formula files.
