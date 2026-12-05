# Requirement: Each repo records the atm-bd and extension versions installed in it

**Status:** Draft  
**Version:** 0.1.1  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  

---

## REQ-ABD-0024: Each repo records the atm-bd and extension versions installed in it

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- atm-bd MUST write the installed record of a repo each time it writes installed files into that repo.

### Rationale

The machine's atm-bd knows only its own version; a record in the repo is the only offline way for `atm-bd start` to know which version the repo's installed files came from (Rand Lee, Q28: every repo must be upgraded, per repo).

### Success Criteria

**Acceptance Criteria:**

- [ ] Install atm-bd-lite and one extension into a fresh repo and verify `.atm-bd/installed.toml` lists the atm-bd version equal to `atm_bd.__version__` and that extension's installed version.
- [ ] Upgrade the machine's atm-bd, run `atm-bd install` in that repo, and verify the installed record lists the new atm-bd version.

### Dependencies

**Related:**

- ADR-ABD-0006
- REQ-ABD-0025

### Implementation Notes

Source: Rand Lee's Q28 rulings (3 Dec 2026, rulings-1120 entries 15:26, 15:51 and 16:10): "we should use semver for breaking changes"; every repo with atm-bd, hexide-bd or a future extension must be brought to the most recent version when the machine's binaries or wheel upgrade, per repo, not once per computer; notifying alpha-prime@hermes is part of the release process, not the product; atm-bd start blocks on any out-of-date version, with an --override flag. The file `.atm-bd/installed.toml` and the `--override` flag remain approved. Rand Lee later clarified that the remedy is `atm-bd install`, which overwrites installed files.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0006
