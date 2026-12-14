# Requirement: Declare a profile-base in profile.toml

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0076: Declare a profile-base in profile.toml

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- A profile that has a profile-base MUST declare it with `base = "<profile-base>"` in its `profile.toml`.

### Rationale

This records the declaration rule in ANC-116.

### Success Criteria

Inspect a profile that has a profile-base and confirm its `profile.toml` declares it with `base = "<profile-base>"`.
