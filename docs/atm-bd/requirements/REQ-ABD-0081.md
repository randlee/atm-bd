# Requirement: Phase report generation and pinned profile versions

**Status:** Draft
**Version:** 0.1.0
**Created:** 2026-12-13
**Last Updated:** 2026-12-13
**Owner:** Rand Lee

---

## REQ-ABD-0081: Phase report generation and pinned profile versions

**Status:** Draft

### Requirement Statement

**MUST statements:**

- For each profile, atm-bd MUST place the phase-ending report under `site/reports/v<repository-version>/<profile>/phase-<phase>/` in the repository that owns the phase.
- The release preflight MUST refuse a phase closed since the previous release tag when either `index.html` or `phase.json` is missing from that phase's report folder.
- When a phase is cancelled, its phase-ending report MUST list the beads cancelled by that action and the cancellation reason.
- `atm-bd install` MUST use the version-specific virtual environment named by the profile's `SKILL.md` version, without downgrading or substituting a different version.

### Rationale

The same report location and preflight rule let each profile use the shared report stack. A cancelled phase still needs a report documenting its work and issues. Profile-version-specific environments let prereleases support builds and verification without making a prerelease a release gate (ANC-148).

### Success Criteria

**Acceptance Criteria:**

- Run phase-end for a phase with a profile version and verify its phase report is under `site/reports/v<repository-version>/<profile>/phase-<phase>/`.
- Close a phase since the previous release tag without `index.html` and then without `phase.json`; in each case verify release preflight refuses. Add both files and verify it passes.
- Cancel a phase with open beads and a report step; verify the report lists the cancelled beads and cancellation reason.
- Install a profile at its named `SKILL.md` version and verify the corresponding version-specific environment is selected; verify an unavailable or older version does not downgrade or substitute another version.

### Dependencies

**Related:**

- REQ-ABD-0052
