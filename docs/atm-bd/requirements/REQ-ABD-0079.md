# Requirement: Allow repositories to install one or several profiles sharing a base

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0079: Allow repositories to install one or several profiles sharing a base

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm-bd install` MUST allow a repository to have either one or several profiles that share a `profile-base` installed.

### Rationale

This requirement captures the installation choice in ANC-119.

### Success Criteria

A repository can have one profile sharing a `profile-base` installed, and a repository can have several profiles sharing that `profile-base` installed.
