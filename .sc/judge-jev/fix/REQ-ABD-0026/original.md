# Requirement: atm-bd upgrade brings one repo to the machine atm-bd and backs up modified files

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  

---

## REQ-ABD-0026: atm-bd upgrade brings one repo to the machine atm-bd and backs up modified files

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- atm-bd upgrade MUST replace the installed files of the current repo with those of the machine atm-bd and its installed extensions.
- atm-bd upgrade MUST keep a backup copy of each modified installed file before replacing it.

### Rationale

Rand Lee (Q28) requires every repo to be upgraded to the most recent version when the machine upgrades. A user may have edited an installed file, so the upgrade keeps a copy rather than losing that edit.

### Success Criteria

**Acceptance Criteria:**

- [ ] In a repo installed with atm-bd 1.4.0, upgrade the machine to atm-bd 1.6.0, run `atm-bd upgrade`, and verify each installed file equals the file atm-bd 1.6.0 installs into a fresh repo.
- [ ] Edit one installed file, run `atm-bd upgrade`, and verify a backup copy holding the edited content exists in the repo after the upgrade; verify no backup is made of an unedited installed file.
- [ ] In a repo with no `.atm-bd/installed.toml`, run `atm-bd upgrade` and verify it writes `.atm-bd/installed.toml` listing the machine's `atm_bd.__version__`; then run `atm-bd start` and verify it makes no version refusal.

### Dependencies

**Related:**

- ADR-ABD-0006
- REQ-ABD-0024

### Implementation Notes

Source: Rand Lee's Q28 rulings (3 Dec 2026, rulings-1120 entries 15:26, 15:51 and 16:10): "we should use semver for breaking changes"; every repo with atm-bd, hexide-bd or a future extension must be upgraded to the most recent version when the machine's binaries or wheel upgrade, per repo, not once per computer; notifying alpha-prime@hermes is part of the release process, not the product; atm-bd start blocks on any out-of-date version, with an --override flag. The file `.atm-bd/installed.toml`, the command `atm-bd upgrade`, the `--override` flag and the backups are approved by Rand Lee (16:10).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0006