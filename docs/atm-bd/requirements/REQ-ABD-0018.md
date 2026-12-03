# Requirement: Each extension wheel pins the newest atm-bd exactly

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABD-0018: Each extension wheel pins the newest atm-bd exactly

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each extension wheel MUST declare its atm-bd dependency as the exact pin `atm-bd==X.Y.Z`.
- The release CI of an extension MUST fail when the X.Y.Z of its pin is not the newest atm-bd version.

### Rationale

An exact pin makes pip install atm-bd and the extension together at matching versions. Checking the pin against PyPI in release CI guarantees that installing an extension brings the newest atm-bd, with no network call at run time.

### Success Criteria

**Acceptance Criteria:**

- [ ] Inspect the Requires-Dist metadata of each built extension wheel and verify it lists `atm-bd==X.Y.Z` with no other atm-bd requirement.
- [ ] Run the extension's release CI with a pin one version below the newest atm-bd version on PyPI and verify the job fails; run it with the newest atm-bd version and verify the pin check passes; publish a newer prerelease and verify the pin check still passes with the newest non-prerelease version.

### Dependencies

**Related:**

- ADR-ABD-0005

### Implementation Notes

Source: proposal 'no mixed versions of atm-bd and its extensions' (ab-lead, 2 Dec 2026, share/atm-bd/atm-bd-version-check.md), approved by arch-ai; Rand Lee 17:43 PT on 2 Dec 2026: install must require the latest atm-bd, and every skill must detect an out-of-date atm-bd and refuse until it is upgraded. The extension's release CI writes the pin.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0002
- ADR-ABD-0005