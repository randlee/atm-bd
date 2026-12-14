# Requirement: Release preflight requires downstream profiles to install, lint and compile together

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-14  
**Last Updated:** 2026-12-14  
**Owner:** Rand Lee  

---

## REQ-ABD-0083: Release preflight requires downstream profiles to install, lint and compile together

**Status:** Draft  

### Requirement Statement

A CI job installs every downstream profile package together, at its latest release, into one scratch repository per harness and checks them with `atm-bd lint` and `atm-bd compile`; a release is not published unless that job is green.

**MUST statements:**

- For each of the `.claude`, `.codex` and `.cursor` harness directories, the `downstream-profiles` CI job MUST install the latest PyPI release of every package listed in the GitHub repository variable `DOWNSTREAM_PROFILE_PACKAGES` into one new repository that has no `pyproject.toml`.
- The `downstream-profiles` CI job MUST fail when, in any repository it installed into, `atm-bd lint --repo <repository>` prints any output or `atm-bd compile <profile>` reports an issue for any installed profile.

**MUST NOT statements:**

- The release workflow MUST NOT publish a release unless the `downstream-profiles` CI job is green on the release head commit.

### Rationale

Profiles installed side by side can write a profile-owned path twice, ship differing copies of a shared file, or break each other's compile; installing them together before publish shows that conflict before users see it (Rand 2026-12-15 01:05-01:07 PT, relayed by arch-ai). The package list lives in a GitHub repository variable rather than a file or code in atm-bd so atm-bd stays neutral of its downstream profiles (Rand 2026-12-15 07:03 PT). A downstream release can therefore turn atm-bd's CI red; that is intended.

### Success Criteria

**Acceptance Criteria:**

- [ ] With `DOWNSTREAM_PROFILE_PACKAGES` listing two packages, the job log shows three repositories, one per harness directory, each with both packages installed at their latest PyPI version and no `pyproject.toml`.
- [ ] Installing two packages that write the same profile-owned path, or differing copies of a shared path, makes `atm-bd lint` print a line and the job fail; a profile whose compile reports an issue makes the job fail.
- [ ] A release run on a head where the `downstream-profiles` job is red or missing publishes nothing.

### Related Documents

`lint-design.md` (Four-profile preflight).