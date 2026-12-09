# Requirement: Each installed profile has its own quality-mgr extension file

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-09  
**Last Updated:** 2026-12-09  
**Owner:** Rand Lee  

---

## REQ-ABD-0043: Each installed profile has its own quality-mgr extension file

**Status:** Draft  

### Requirement Statement

Every profile that `atm-bd install` installs, whether one of atm-bd's own profiles (`atm-bd-orchestration`, `atm-bd-lite`) or another package's profile, has its own quality-mgr extension file, `quality-mgr.<profile>.md`, installed with that profile in each harness directory (`.claude`, `.codex`, `.cursor`). `quality-mgr.md` loads the file of the profile of the phase being reviewed.

**MUST statements:**

- For each profile `<profile>` that `atm-bd install` installs, the installer MUST write `<harness>/assets/<profile>/quality-mgr/quality-mgr.<profile>.md` in each of `.claude`, `.codex` and `.cursor`.
- The installer MUST copy that file from the file in the profile package that the `qa` key of the `[roles]` table of the profile's `roles.toml` names.
- When `quality-mgr.md` reviews phase `<x>`, it MUST load `<harness>/assets/<p>/quality-mgr/quality-mgr.<p>.md`, where `<p>` is the `profile` value of the `[plugin]` table of `.atm-bd/phase-<x>.toml`.

**MUST NOT statements:**

- When no phase is under review, `quality-mgr.md` MUST NOT load any `quality-mgr.<profile>.md` file.
- A `quality-mgr.<profile>.md` file MUST NOT repeat a rule that `quality-mgr.md` holds.
- `atm-bd install` MUST NOT write any file under `skills/*/roles/`.

### Rationale

Today the `atm-bd-orchestration` quality-mgr file is `roles/quality-mgr.md`, installed under `skills/atm-bd-orchestration/roles/` (wrong name and place), and the `atm-bd-lite` file is `roles/quality-mgr.atm-bd.md` (wrong name). One name and place per profile lets `quality-mgr.md` find the right file when a repository has several profiles installed. The layout copies the Rust language extension, installed at `.claude/assets/sc-rust/quality-mgr/quality-mgr.rust.md`. The profile declares its file in the `roles.toml` it already has, so a profile package needs no installer change. The extension holds only what differs from `quality-mgr.md`, so a rule has one home.

### Success Criteria

**Acceptance Criteria:**

- [ ] For each of `atm-bd-orchestration` and `atm-bd-lite`, a clean `atm-bd install` of that profile into a fresh test repository, with `HOME` set to a temporary directory, writes exactly that profile's `quality-mgr.<profile>.md` under `<harness>/assets/<profile>/quality-mgr/` in each of `.claude`, `.codex` and `.cursor`.
- [ ] In each of those installs, each written `quality-mgr.<profile>.md` is byte-identical to the file that the profile's `roles.toml` `[roles]` `qa` key names.
- [ ] In each of those installs, no file exists under `<harness>/skills/*/roles/`.
- [ ] With two profiles installed and `.atm-bd/phase-<x>.toml` naming one of them in `[plugin]` `profile`, the `quality-mgr.md` instructions name `<harness>/assets/<that profile>/quality-mgr/quality-mgr.<that profile>.md` as the file to load for phase `<x>`, and name no file to load when no phase is given.

### Dependencies

**Related:**

- REQ-ABD-0041

### Implementation Notes

Source: Rand Lee, relayed by arch-ai on 9 Dec 2026: every installed profile has its own quality-mgr extension file named `quality-mgr.<profile>.md`, installed by the atm-bd installer with that profile; this covers atm-bd's own profiles and any other package's profile that `atm-bd install` installs.