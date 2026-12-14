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

- `atm-bd install <plugin> --repo <repo>` MUST replace each installed file in the current repo that has not been edited after atm-bd last wrote it with its counterpart from the profile virtual environment selected by the profile’s `SKILL.md` version, without substituting another version.

### Rationale

Rand Lee (Q28) requires every repo to be brought to the most recent version when the machine upgrades. The install command refreshes files that remain as atm-bd last wrote them.

### Success Criteria

**Acceptance Criteria:**

- [ ] In a repo installed with atm-bd 1.4.0, select the profile virtual environment for version 1.6.0, run `atm-bd install atm-bd-lite --repo <repo>`, and verify each unedited installed file equals the corresponding file the 1.6.0 profile environment installs into a fresh repo.
- [ ] In a repo with no `.atm-bd/installed.toml`, run `atm-bd install atm-bd-lite --repo <repo>` and verify it writes `.atm-bd/installed.toml` listing the selected profile virtual environment's `atm_bd.__version__`; then run `atm-bd start` and verify it makes no version refusal.

### Dependencies

**Related:**

- ADR-ABD-0006
- REQ-ABD-0024
- REQ-ABD-0073

### Implementation Notes

Source: Rand Lee's Q28 rulings (3 Dec 2026, rulings-1120 entries 15:26, 15:51 and 16:10): "we should use semver for breaking changes"; every repo with atm-bd, hexide-bd or a future extension must be brought to the most recent version when the machine's binaries or wheel upgrade, per repo, not once per computer; notifying alpha-prime@hermes is part of the release process, not the product; atm-bd start blocks on any out-of-date version, with an --override flag. The file `.atm-bd/installed.toml` and the `--override` flag remain approved. For PR #91, Rand Lee clarified that `atm-bd install <plugin> --repo <repo>` refreshes installed files, with no separate upgrade subcommand or backup behavior. Edited-file behavior now follows REQ-ABD-0073; its warn/keep/--force rule supersedes older wording that implied edited files were overwritten without --force.

G7-2 and REQ-ABD-0081 select the profile virtual environment named by `SKILL.md` without substitution and supersede the edited-file warning, keep and `--force` acceptance case (Rand approval 2026-12-13 20:50 PT; arch-ai message `01M9SE6VS02M9Z3TGGH8YSZVDX`).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0006
