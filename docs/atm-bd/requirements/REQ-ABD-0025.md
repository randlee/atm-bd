# Requirement: atm-bd start refuses a repo whose installed record is behind the machine atm-bd

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  

---

## REQ-ABD-0025: atm-bd start refuses a repo whose installed record is behind the machine atm-bd

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- atm-bd start MUST refuse with the version mismatch error when the atm-bd version in the installed record is lower than the machine atm-bd version.
- atm-bd start MUST skip the installed-record version check when it is given --override.

### Rationale

Rand Lee (Q28, 16:10): atm-bd start blocks on any out-of-date version, because agents ignore warnings (Q30); the refusal uses the same error and remedy as REQ-ABD-0021. `--override` lets a user run a repo behind on purpose. The check concerns the atm-bd version only; extension versions are ADR-ABD-0006 open question 4. A record newer than the machine atm-bd, of a higher major version or a higher version within the same major, is not covered here (ADR-ABD-0006 open question 2).

### Success Criteria

**Acceptance Criteria:**

- [ ] With machine atm-bd 2.0.0 and an installed record of atm-bd 1.4.0, and with machine atm-bd 1.6.1 and an installed record of atm-bd 1.6.0, run `atm-bd start` and verify each refuses with ErrorId ATM_BD_VERSION_MISMATCH and remedy `atm-bd upgrade`.
- [ ] With machine atm-bd 1.6.1 and an installed record of atm-bd 1.6.0, run `atm-bd start --override` and verify it makes no version refusal and runs its start checks.
- [ ] With machine atm-bd 1.6.0 and an installed record of atm-bd 1.6.0, run `atm-bd start` and verify it makes no version refusal.

### Dependencies

**Related:**

- ADR-ABD-0006
- ADR-ABD-0005
- REQ-ABD-0021
- REQ-ABD-0024

### Implementation Notes

Source: Rand Lee's Q28 rulings (3 Dec 2026, rulings-1120 entries 15:26, 15:51 and 16:10): "we should use semver for breaking changes"; every repo with atm-bd, hexide-bd or a future extension must be upgraded to the most recent version when the machine's binaries or wheel upgrade, per repo, not once per computer; notifying alpha-prime@hermes is part of the release process, not the product; atm-bd start blocks on any out-of-date version, with an --override flag. The file `.atm-bd/installed.toml`, the command `atm-bd upgrade`, the `--override` flag and the backups are approved by Rand Lee (16:10).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0006