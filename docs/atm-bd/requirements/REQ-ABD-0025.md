# Requirement: atm-bd start checks profile versions

**Status:** Draft  
**Version:** 0.4.0  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0025: atm-bd start checks profile versions

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When a profile's version in the repository's `SKILL.md` is older than the installed version of that profile, `atm-bd start` MUST print a warning.
- When a profile's version in the repository's `SKILL.md` is older than the installed version of that profile, `atm-bd start` MUST refuse to proceed unless `--override` is supplied.
- When the atm-bd version in a profile's virtual environment is below that profile's minimum required atm-bd version, `atm-bd start` MUST print one line reporting the mismatch.

### Rationale

The repository selects a profile version through its `SKILL.md`. A newer installed profile can require attention before starting, while `--override` allows the operator to proceed. The profile's minimum atm-bd version identifies an incompatible runtime without using `.atm-bd/installed.toml` as a start gate.

### Success Criteria

**Acceptance Criteria:**

- [ ] Install a profile whose installed version is newer than the repository's `SKILL.md` version. Run `atm-bd start` without `--override` and verify it prints a warning and refuses to proceed; repeat with `--override` and verify the warning is printed and the version check permits start to proceed.
- [ ] Run `atm-bd start` with the atm-bd version in the profile's virtual environment below the profile's minimum required atm-bd version, and verify it prints one line reporting the mismatch.
- [ ] Remove `.atm-bd/installed.toml` and verify its absence alone does not make `atm-bd start` refuse on an installed-record version check.

### Dependencies

**Related:**

- ADR-ABD-0006
- REQ-ABD-0024

### Implementation Notes

Source: Rand's approved G7-4 and G7-5 rulings in `share/atm-bd/plan-final-reports-and-pinning.md`, 13 Dec 2026. G7-4 removes the installed-record start gate and `ATM_BD_VERSION_MISMATCH`; G7-5 specifies the profile-version warning, `--override`, and the one-line minimum-version message. The profile's minimum requirement is read through `importlib.metadata.requires`.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0006
