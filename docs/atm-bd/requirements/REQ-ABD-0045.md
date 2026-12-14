# Requirement: Each active phase adds one line naming the profile's role file

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-09  
**Last Updated:** 2026-12-09  
**Owner:** Rand Lee  

---

## REQ-ABD-0045: Each active phase adds one line naming the profile's role file

**Status:** Draft  

### Requirement Statement

While a phase is active, `atm-bd instructions --harness <harness>` adds, after the base directive line, one line per phase role that points the agent at the profile's role file.

**MUST statements:**

- For each active phase <phase> of profile <profile> and each of the identity's phase roles that the profile registers, `atm-bd instructions --harness <harness>` MUST print `<profile> active on phase <phase>; read <path>`, where <path> is the absolute repository path of the one installed copy of the file that the role names in that package's `assets/roles.toml` `[roles]`, under `.atm-bd/<profile>/roles/` or, when shared, `.atm-bd/<profile-base>/roles/`.

### Rationale

A profile adds role guidance only while its phase is active, so the agent needs a pointer to that guidance only then. The profile's `assets/roles.toml` `[roles]` table is the only role registration, so the line names the file that table gives, as an absolute path to its one installed repository copy, which the agent can read from any working directory. The phase lead keeps its roster role line and gets its `phase-lead` line in addition, so the base guidance is never lost. A role that only the profile registers gets its line the same way.

### Success Criteria

**Acceptance Criteria:**

- [ ] For a roster `qa` identity with phase `p1` of profile `atm-bd-lite` active, where the installed `atm-bd-lite` package's `assets/roles.toml` `[roles]` has `qa = "<file>"`, `atm-bd instructions --harness claude` prints `Read .claude/agents/quality-mgr.md for your directive` followed by `atm-bd-lite active on phase p1; read <pkg>/<file>`, where <pkg> is the absolute repository path to the role directory under `.atm-bd/atm-bd-lite/roles/` or the shared `.atm-bd/<profile-base>/roles/` directory.
- [ ] For the identity named as phase_lead in the phase file of active phase `p1` of profile `atm-bd-lite`, with roster role `dev` and both `dev` and `phase-lead` in `[roles]`, `atm-bd instructions --harness claude` prints one `atm-bd-lite active on phase p1; read <path>` line for the `dev` file and one for the `phase-lead` file.
- [ ] For a roster role registered in the profile's `[roles]` but in no other profile or atm-bd default, with a phase of that profile active, `atm-bd instructions --harness claude` prints `<profile> active on phase <phase>; read <path>` with <path> the absolute repository path of the one installed role-file copy under `.atm-bd/<profile>/roles/`.
- [ ] For any identity with phase `p1` of profile `atm-bd-lite` active, `atm-bd instructions --harness claude` prints each `atm-bd-lite active on phase p1; read <path>` line after the REQ-ABD-0044 base directive line.
- [ ] For a roster `qa` identity with no phase active, `atm-bd instructions --harness claude` prints `Read .claude/agents/quality-mgr.md for your directive` and no line containing `active on phase`.

### Dependencies

**Related:**

- REQ-ABD-0043
- REQ-ABD-0044
- REQ-ABD-0046

### Implementation Notes

Source: atm-bd role startup, final design v3, arch-ai for Rand Lee, 9 Dec 2026 (`~/.config/atm/share/sc-ai/atm-bd-startup-design-v3.md`), and Rand's final ruling relayed in msg 01M9DFSTR180KJW24B62ET0T2F (record R3). In the statement, "it" is `atm-bd instructions --harness <harness>` and "the R2 line" is the base directive line of REQ-ABD-0044. The ordering after that line is an acceptance test, not part of the statement, as arch-ai approved in msg 01M9DH0H95M7B8MXW3BKF2YMWH.
