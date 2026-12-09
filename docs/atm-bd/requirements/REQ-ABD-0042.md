# Requirement: atm-bd install never writes the global session hooks

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-08  
**Last Updated:** 2026-12-09  
**Owner:** Rand Lee  

---

## REQ-ABD-0042: atm-bd install never writes the global session hooks

**Status:** Draft  

### Requirement Statement

The global session hook files are `~/.claude/settings.json`, `~/.codex/hooks.json` and `~/.cursor/hooks.json`. They are shared by every tool on the machine, so installing a profile leaves them alone.

**MUST statements:**

- A `PHASE_BEADS_INVALID` error about one bead MUST name that bead.
- When a `PHASE_BEADS_INVALID` error is about no single bead, it MUST name `none` as its bead.
- A `PHASE_BEADS_INVALID` error MUST name the rule that was broken.

**MUST NOT statements:**

- `atm-bd install <profile>` MUST NOT write a global session hook file.

### Rationale

Rand Lee, 8 Dec 2026 (via ab-lead): "You can't rewrite the global session hooks without very careful maintenance." On 7 Dec, installing a profile from develop rewrote all three files to point at the venv that ran the install, and ab-lead restored them from their backups. Rand Lee, 9 Dec 2026 (via arch-ai and ab-lead): changes to `atm-bd install-hooks` wait until Rand reopens hooks install, so this record covers only `atm-bd install <profile>`.

### Success Criteria

**Acceptance Criteria:**

- [ ] With an isolated HOME, `atm-bd install <profile>` leaves all three files absent or byte-for-byte unchanged.
- [ ] In CI, a clean install of a profile is followed by a check that none of the three files exists in HOME.
- [ ] Every test runs with HOME set to a temporary directory.
- [ ] When `bd list --json` fails, `atm-bd verify --phase <x>` prints `PHASE_BEADS_INVALID` with `bead=none`, the rule `bd list --json exits 0 and prints a JSON array`, and the cause.

### Dependencies

**Related:**

- REQ-ABD-0036
- REQ-ABD-0041

### Implementation Notes

Source: bead abd-1ua.99; ab-lead, 8 Dec 2026: "Only an explicit 'atm-bd install-hooks' may write them. Also: PHASE_BEADS_INVALID must name the bead and the rule broken." ab-lead, 9 Dec 2026: rework to the cli change, the PHASE_BEADS_INVALID detail, the HOME fixtures and the CI assert.

The install command in `cli.py` calls only the profile's install; it no longer calls `session_start/install.py`. The core's only bead check is that `bd list --json` exits 0 and prints a JSON array; it checks no single bead, so its error names `bead=none`.

### Related Documents

**Requirements:**

- REQ-ABD-0036
- REQ-ABD-0041
