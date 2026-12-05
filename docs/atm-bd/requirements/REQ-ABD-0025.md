# Requirement: atm-bd start refuses a repo that is out of date

**Status:** Draft  
**Version:** 0.3.2  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  

---

## REQ-ABD-0025: atm-bd start refuses a repo that is out of date

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- atm-bd start MUST refuse with the version mismatch error when the repo is out of date.
- atm-bd start MUST skip the installed-record version check when it is given --override.

### Rationale

Rand Lee (Q28, 16:10): atm-bd start blocks on any out-of-date version, because agents ignore warnings (Q30); the refusal uses the same error and runnable remedy as REQ-ABD-0021. When the plugin and repo are known from the phase config, the remedy names them; otherwise it keeps `<plugin>` and `<repo>`. A repo with no installed record counts as out of date, and `atm-bd install <plugin> --repo <repo>` overwrites the repo's installed files and writes the record. `--override` lets a user run an out-of-date repo on purpose. The check concerns the atm-bd version only; extension versions are ADR-ABD-0006 open question 3. A record newer than the machine atm-bd, of a higher major version or a higher version within the same major, is not covered here (ADR-ABD-0006 open question 2).

### Success Criteria

**Acceptance Criteria:**

- [ ] With machine atm-bd 2.0.0 and an installed record of atm-bd 1.4.0, and with machine atm-bd 1.6.1 and an installed record of atm-bd 1.6.0, use a phase config naming plugin `atm-bd-lite` and its repo path, run `atm-bd start`, and verify each refuses with ErrorId ATM_BD_VERSION_MISMATCH and remedy `atm-bd install atm-bd-lite --repo <repo>` using that repo's path.
- [ ] In a repo with no `.atm-bd/installed.toml`, use a phase config naming plugin `atm-bd-lite`, run `atm-bd start`, and verify it refuses with ErrorId ATM_BD_VERSION_MISMATCH and remedy `atm-bd install atm-bd-lite --repo <repo>` using that repo's path; run that command, then run `atm-bd start` and verify it makes no version refusal and runs its start checks. Also run `atm-bd start --override` before install and verify it makes no version refusal and runs its start checks.
- [ ] With machine atm-bd 1.6.1 and an installed record of atm-bd 1.6.0, run `atm-bd start --override` and verify it makes no version refusal and runs its start checks.
- [ ] With machine atm-bd 1.6.0 and an installed record of atm-bd 1.6.0, run `atm-bd start` and verify it makes no version refusal.

### Dependencies

**Related:**

- ADR-ABD-0006
- ADR-ABD-0005
- REQ-ABD-0021
- REQ-ABD-0024

### Implementation Notes

Source: Rand Lee's Q28 rulings (3 Dec 2026, rulings-1120 entries 15:26, 15:51 and 16:10): "we should use semver for breaking changes"; every repo with atm-bd, hexide-bd or a future extension must be brought to the most recent version when the machine's binaries or wheel upgrade, per repo, not once per computer; notifying alpha-prime@hermes is part of the release process, not the product; atm-bd start blocks on any out-of-date version, with an --override flag. The file `.atm-bd/installed.toml` and the `--override` flag remain approved. Revised by Rand Lee's rule as given by arch-ai (3 Dec 2026, 17:05): a repo with no `.atm-bd/installed.toml` makes atm-bd start refuse with ATM_BD_VERSION_MISMATCH and remedy `atm-bd install`, which writes the record; `--override` still skips the check. Rand Lee later clarified that install overwrites installed files; there is no backup behavior.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0006
