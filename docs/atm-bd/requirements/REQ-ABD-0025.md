# Requirement: atm-bd start checks the repo's installed record against the machine atm-bd

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  

---

## REQ-ABD-0025: atm-bd start checks the repo's installed record against the machine atm-bd

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- atm-bd start MUST refuse with the version mismatch error when the atm-bd major version in the installed record is lower than the major version of the machine atm-bd.
- atm-bd start MUST print a warning and continue when only the atm-bd version in the installed record is lower than the machine atm-bd within the same major version.

### Rationale

By semver (Rand Lee, Q28) a lower major version means the repo's installed files may not work with the machine's atm-bd, so start refuses with the same error and remedy as REQ-ABD-0021. Within a major version nothing breaking changed, so a warning reports the gap without an artificial failure (Rand Lee, Q11). The warning concerns the atm-bd version only; extension versions are ADR-ABD-0006 open question 5. A record newer than the machine atm-bd, of any higher major version or a higher version within the same major, is not covered here (ADR-ABD-0006 open question 4).

### Success Criteria

**Acceptance Criteria:**

- [ ] With machine atm-bd 2.0.0 and an installed record of atm-bd 1.4.0, run `atm-bd start` and verify it refuses with ErrorId ATM_BD_VERSION_MISMATCH and remedy `atm-bd upgrade`.
- [ ] With machine atm-bd 1.6.0 and an installed record of atm-bd 1.4.0, run `atm-bd start` and verify it prints a warning naming both versions and then runs its start checks.
- [ ] With machine atm-bd 1.6.0 and an installed record of atm-bd 1.6.0, run `atm-bd start` and verify it prints no version warning.

### Dependencies

**Related:**

- ADR-ABD-0006
- ADR-ABD-0005
- REQ-ABD-0021
- REQ-ABD-0024

### Implementation Notes

Source: Rand Lee's Q28 ruling (3 Dec 2026, rulings-1120 entries 15:26 and 15:51): "we should use semver for breaking changes"; every repo with atm-bd, hexide-bd or a future extension must be upgraded to the most recent version when the machine's binaries or wheel upgrade, per repo, not once per computer; atm-bd could recommend upgrading all repos, not as a subcommand, coordinated with alpha-prime@hermes. The file name `.atm-bd/installed.toml` and the command name `atm-bd upgrade` are proposed names pending Rand Lee.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0006