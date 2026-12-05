# Requirement: atm-bd install refreshes one repo from the machine atm-bd

**Status:** Draft  
**Version:** 0.2.2  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  

---

## REQ-ABD-0026: atm-bd install refreshes one repo from the machine atm-bd

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm-bd install <plugin> --repo <repo>` MUST replace the installed files of the current repo with those of the machine atm-bd and its installed extensions.

### Rationale

Rand Lee (Q28) requires every repo to be brought to the most recent version when the machine upgrades. `atm-bd install <plugin> --repo <repo>` overwrites the current repo's installed files; it does not preserve edited files in backups.

### Success Criteria

**Acceptance Criteria:**

- [ ] In a repo installed with atm-bd 1.4.0, upgrade the machine to atm-bd 1.6.0, run `atm-bd install atm-bd-lite --repo <repo>`, and verify each installed file equals the file atm-bd 1.6.0 installs into a fresh repo.
- [ ] Edit one installed file, run `atm-bd install atm-bd-lite --repo <repo>`, and verify the installed file is overwritten with the machine version; no backup behavior is required.
- [ ] In a repo with no `.atm-bd/installed.toml`, run `atm-bd install atm-bd-lite --repo <repo>` and verify it writes `.atm-bd/installed.toml` listing the machine's `atm_bd.__version__`; then run `atm-bd start` and verify it makes no version refusal.

### Dependencies

**Related:**

- ADR-ABD-0006
- REQ-ABD-0024

### Implementation Notes

Source: Rand Lee's Q28 rulings (3 Dec 2026, rulings-1120 entries 15:26, 15:51 and 16:10): "we should use semver for breaking changes"; every repo with atm-bd, hexide-bd or a future extension must be brought to the most recent version when the machine's binaries or wheel upgrade, per repo, not once per computer; notifying alpha-prime@hermes is part of the release process, not the product; atm-bd start blocks on any out-of-date version, with an --override flag. The file `.atm-bd/installed.toml` and the `--override` flag remain approved. For PR #91, Rand Lee clarified that the runnable command is `atm-bd install <plugin> --repo <repo>`, which overwrites installed files; no separate upgrade subcommand or backup behavior is required.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0006
