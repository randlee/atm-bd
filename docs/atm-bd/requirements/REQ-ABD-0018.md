# Requirement: Each extension wheel declares the supported range from the newest atm-bd

**Status:** Superseded  
**Version:** 0.3.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  

---

## REQ-ABD-0018: Each extension wheel declares the supported range from the newest atm-bd

**Status:** Superseded  

### Requirement Statement

Superseded 2026-12-05 by REQ-ABD-0025. The statements below are kept for history.

**MUST statements:**

- Each extension wheel MUST declare its atm-bd dependency as its supported range.
- The release CI of an extension MUST fail when its atm-bd floor is not the newest atm-bd version.

### Rationale

The supported range makes pip install an atm-bd at least as new as the one current when the extension release was created, while a newer atm-bd of the same major version still installs and runs. A breaking change to the extension interface or to installed files is a new atm-bd major version (semver), so the range stops below the next major. Checking the floor against PyPI in release CI guarantees that installing an extension brings an atm-bd at least that new, with no network call at run time. A floor with no upper bound (version 0.2.0) was replaced by the range under Rand Lee's Q28 semver ruling. An exact pin was rejected because it fails on any atm-bd upgrade (Rand Lee, Q11: "don't create artificial failures").

### Success Criteria

**Acceptance Criteria:**

- [ ] Inspect the Requires-Dist metadata of each built extension wheel and verify it lists `atm-bd>=X.Y.Z,<N.0.0`, where N is X plus one, with no other atm-bd requirement.
- [ ] Run the extension's release CI with a floor one version below the newest atm-bd version on PyPI and verify the job fails; run it with the newest atm-bd version and verify the floor check passes; publish a newer prerelease and verify the floor check still passes with the newest non-prerelease version.

### Dependencies

**Related:**

- REQ-ABD-0025

### Implementation Notes

Source: proposal 'no mixed versions of atm-bd and its extensions' (ab-lead, 2 Dec 2026, share/atm-bd/atm-bd-version-check.md), approved by arch-ai; Rand Lee 17:43 PT on 2 Dec 2026: install must require the latest atm-bd, and every skill must detect an out-of-date atm-bd and refuse until it is upgraded. Revised to the floor model by Rand Lee's Q11 ruling (2 Dec 2026): "hexide must be upgraded. don't create artificial failures. b) hexide should have a floor based on when it was created." The extension's release CI writes the floor. Revised to the supported range by Rand Lee's Q28 ruling (3 Dec 2026, 15:26 and 15:51): "we should use semver for breaking changes"; every repo with atm-bd, hexide-bd or a future extension must be upgraded to the most recent version when the machine's atm-bd upgrades, per repo.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0006
