# Requirement: Install profile-base resources in one shared location on install and upgrade

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0077: Install profile-base resources in one shared location on install and upgrade

**Status:** Draft  

### Requirement Statement

The MUST statements below cover profile-base formula and template file placement and installation.

**MUST statements:**

- When a profile declares a profile-base, `atm-bd install` MUST write the profile-base's formula and template files under `.atm-bd/<profile-base>/` and not under `.atm-bd/<profile>/`.
- When `atm-bd install` installs a profile that declares a profile-base, it MUST also install that profile-base's formula and template files.
- After `atm-bd install` has installed two profiles that declare the same profile-base, the repository MUST contain exactly one copy of each formula and template file that the profile-base provides.
- `atm-bd` MUST write a profile-base whenever it installs or upgrades a profile that uses that profile-base.

### Rationale

A base's formula and template files belong in its repository directory, and installation writes those files whenever a profile that uses the base is installed or upgraded. The four statements restate ANC-054, ANC-058, ANC-059, and ANC-117.

### Success Criteria

**Acceptance Criteria:**

- [ ] When a profile manifest declares a base, run `atm-bd install` and verify each formula and template file provided by that base exists under `.atm-bd/<profile-base>/` and not under `.atm-bd/<profile>/`.
- [ ] Run `atm-bd install` for a profile that declares a base and verify the base's formula and template files are written.
- [ ] Install two profiles declaring the same base and verify the repository contains exactly one copy of each formula and template file provided by the base.
- [ ] Install or upgrade a profile that uses a base and verify that the install or upgrade writes the base's formula and template files.
