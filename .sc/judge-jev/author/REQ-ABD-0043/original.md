# Requirement: Each profile installs its own quality-mgr extension, and atm-bd instructions points the qa agent at the active profile's file

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-09  
**Last Updated:** 2026-12-09  
**Owner:** Rand Lee  

---

## REQ-ABD-0043: Each profile installs its own quality-mgr extension, and atm-bd instructions points the qa agent at the active profile's file

**Status:** Draft  

### Requirement Statement

Every profile that `atm-bd install` installs, whether one of atm-bd's own profiles (`atm-bd-orchestration`, `atm-bd-lite`) or another package's profile, has its own quality-mgr extension file, `quality-mgr.<profile>.md`, installed with that profile in each harness directory (`.claude`, `.codex`, `.cursor`). quality-mgr reads only the active profile's file. `atm-bd instructions --identity <id>` tells a qa agent to read it. No hook install changes: injecting this output at session start is out of scope.

**MUST statements:**

- After `atm-bd install` installs profile `<profile>`, `assets/<profile>/quality-mgr/quality-mgr.<profile>.md` MUST exist in the harness directories.
- The installer MUST copy that file from the file in the profile package that the `qa` key of the `[roles]` table of the profile's `roles.toml` names.
- The `atm-bd-orchestration` profile package MUST name its quality-mgr file in the `qa` key of the `[roles]` table of its `roles.toml`.
- When profile `<profile>` is active in phase `<x>`, `atm-bd instructions --identity <id>` for a qa agent MUST print the line `<profile> phase-<x> in progress. Read .claude/assets/<profile>/quality-mgr/quality-mgr.<profile>.md for your directive`.

**MUST NOT statements:**

- When no profile is active, `atm-bd instructions --identity <id>` MUST NOT print a line that names a profile.
- A `quality-mgr.<profile>.md` file MUST NOT repeat a rule that `quality-mgr.md` holds.
- `atm-bd install` MUST NOT write any file under `skills/*/roles/`.

### Rationale

Today the `atm-bd-orchestration` quality-mgr file is `roles/quality-mgr.md`, installed under `skills/atm-bd-orchestration/roles/` (wrong name and place), and the `atm-bd-lite` file is `roles/quality-mgr.atm-bd.md` (wrong name). One name and place per profile copies the Rust language extension, installed at `.claude/assets/sc-rust/quality-mgr/quality-mgr.rust.md`. The profile declares its file in `roles.toml`, so a profile package needs no installer change; `atm-bd-orchestration` gets a `roles.toml` so that it declares its file the same way. quality-mgr reads only the file of the profile of the phase being executed, and `atm-bd instructions` already emits the active phase's role startup lines, so the qa line copies its existing format. The path is repository-relative under `.claude` so that an agent of any harness can read it with no `--harness` option; the installer still writes the same file into `.codex` and `.cursor`. The extension holds only what differs from `quality-mgr.md`, so a rule has one home.

### Success Criteria

**Acceptance Criteria:**

- [ ] For each of `atm-bd-orchestration` and `atm-bd-lite`, a clean `atm-bd install` of that profile into a fresh test repository, with `HOME` set to a temporary directory, writes exactly that profile's `quality-mgr.<profile>.md` under `<harness>/assets/<profile>/quality-mgr/` in each of `.claude`, `.codex` and `.cursor`.
- [ ] In each of those installs, each written `quality-mgr.<profile>.md` is byte-identical to the file that the profile's `roles.toml` `[roles]` `qa` key names.
- [ ] In each of those installs, no file exists under `<harness>/skills/*/roles/`.
- [ ] For each of `atm-bd-orchestration` and `atm-bd-lite` active in phase `sample` (an active hook row for the phase), `atm-bd instructions --identity <id>` for a team member with roster role `qa` prints exactly `<profile> phase-sample in progress. Read .claude/assets/<profile>/quality-mgr/quality-mgr.<profile>.md for your directive`.
- [ ] For each of those profiles active in phase `sample`, with `.<profile>/dev/dev-role.md` present, `atm-bd instructions --identity <id>` for a member with roster role `dev` prints exactly `<profile> phase-sample in progress. Read .<profile>/dev/dev-role.md for your directive`.
- [ ] For each of those profiles active in phase `sample`, with `.<profile>/phase-lead/phase-lead-role.md` present, `atm-bd instructions --identity <id>` for the phase file's `phase_lead` prints exactly `<profile> phase-sample in progress. Read .<profile>/phase-lead/phase-lead-role.md for your directive`.
- [ ] With phase `sample`'s file present but no active hook or cron row for it, `atm-bd instructions --identity <id>` for a member with roster role `qa` prints no line that names a profile.

### Dependencies

**Related:**

- REQ-ABD-0041

### Implementation Notes

Source: Rand Lee, relayed by arch-ai on 9 Dec 2026: every installed profile has its own quality-mgr extension file named `quality-mgr.<profile>.md`, installed by the atm-bd installer with that profile; this covers atm-bd's own profiles and any other package's profile that `atm-bd install` installs. Corrections, Rand Lee, relayed on 9 Dec 2026: quality-mgr reads only the active profile's file, the profile of the phase being executed; `atm-bd instructions --identity <id>` (`crates/atm-bd-types/python/atm_bd/instructions.py`) emits the instruction for a qa agent; with no active profile it emits nothing profile-specific; Rand's global session-start hook will inject this output later, out of scope here, so no hook install changes. Decision relayed by the coordinator: the qa line copies the default `session_context` format in `profile.py`, with a `.claude` path, and no `--harness` option is added. A phase is active when `atm hook list` or `atm cron list` has an active row for it, as `_active_phases` in `instructions.py` reads it. The qa line comes from the profile's `session_context` for role `qa`. Today `atm-bd-orchestration`'s qa file is `crates/atm-bd-types/python/atm_bd/roles/quality-mgr.md` with no `roles.toml`, and `atm-bd-lite`'s `roles.toml` names `roles/quality-mgr.atm-bd.md`.