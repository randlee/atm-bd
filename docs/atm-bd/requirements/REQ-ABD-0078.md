# Requirement: Upgrade profiles sharing a profile-base together or refuse a single-profile upgrade

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0078: Upgrade profiles sharing a profile-base together or refuse a single-profile upgrade

**Status:** Draft  

### Requirement Statement

Coordinated upgrades for profiles sharing a base.

**MUST statements:**

- For an upgrade request for one profile that shares a base, atm-bd MUST either upgrade all profiles sharing that base or refuse the request.

### Rationale

This requirement records the A6 upgrade policy for profiles that share a base (ANC-118).

### Success Criteria

When an upgrade is requested for one profile in a shared base, verify that all profiles sharing the base are upgraded or the request is refused.
