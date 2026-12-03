# Requirement: Each extension wheel declares the newest atm-bd as its floor

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABD-0018: Each extension wheel declares the newest atm-bd as its floor

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each extension wheel MUST declare its atm-bd dependency as the floor `atm-bd>=X.Y.Z`.
- The release CI of an extension MUST fail when the X.Y.Z of its floor is not the newest atm-bd version.

### Rationale

A floor makes pip install an atm-bd at least as new as the one current when the extension release was created, while a newer atm-bd still installs and runs. Checking the floor against PyPI in release CI guarantees that installing an extension brings an atm-bd at least that new, with no network call at run time. An exact pin was rejected because it fails on any atm-bd upgrade (Rand Lee, Q11: "don't create artificial failures").

### Success Criteria

**Acceptance Criteria:**

- [ ] Inspect the Requires-Dist metadata of each built extension wheel and verify it lists `atm-bd>=X.Y.Z` with no other atm-bd requirement and no upper bound.
- [ ] Run the extension's release CI with a floor one version below the newest atm-bd version on PyPI and verify the job fails; run it with the newest atm-bd version and verify the floor check passes; publish a newer prerelease and verify the floor check still passes with the newest non-prerelease version.

### Dependencies

**Related:**

- ADR-ABD-0005

### Implementation Notes

Source: proposal 'no mixed versions of atm-bd and its extensions' (ab-lead, 2 Dec 2026, share/atm-bd/atm-bd-version-check.md), approved by arch-ai; Rand Lee 17:43 PT on 2 Dec 2026: install must require the latest atm-bd, and every skill must detect an out-of-date atm-bd and refuse until it is upgraded. Revised to the floor model by Rand Lee's Q11 ruling (2 Dec 2026): "hexide must be upgraded. don't create artificial failures. b) hexide should have a floor based on when it was created." The extension's release CI writes the floor.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0002
- ADR-ABD-0005