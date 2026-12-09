# Requirement: atm-bd instructions prints the startup lines

**Status:** Draft  
**Version:** 0.5.0  
**Created:** 2026-12-09  
**Last Updated:** 2026-12-09  
**Owner:** Rand Lee  

---

## REQ-ABD-0043: atm-bd instructions prints the startup lines

**Status:** Draft  

### Requirement Statement

`atm-bd instructions --harness <harness>` prints the session, team and identity, then one directive line per role the identity holds.

**MUST statements:**

- `atm-bd instructions --harness <harness>` MUST print the session id from the hook JSON on stdin, the ATM team and the identity.
- For each role the identity holds (its roster role, plus `phase-lead` when it is the phase lead), it MUST print `Read .<harness>/agents/<agent>.md for your directive`, where <agent> is `quality-mgr` for `qa` and otherwise the role name.

### Rationale

An agent starting a session needs to know which session, team and identity it runs as, and which directive file to read for each role it holds. The phase lead keeps its roster role's line as well, so that line is never lost. Rand's global session-start scripts will later make one call to `atm-bd instructions --harness <harness>`.

### Success Criteria

**Acceptance Criteria:**

- [ ] For a roster `qa` identity with no phase active, `atm-bd instructions --harness claude` prints the session id, team and identity, and the role line `Read .claude/agents/quality-mgr.md for your directive`.
- [ ] For the phase lead whose roster role is `dev`, `atm-bd instructions --harness claude` prints both `Read .claude/agents/dev.md for your directive` and `Read .claude/agents/phase-lead.md for your directive`.
- [ ] For an identity missing from the roster, `atm-bd instructions --harness claude` prints exactly one line on stderr and nothing on stdout.
- [ ] For a roster `qa` identity, `--harness claude` prints `Read .claude/agents/quality-mgr.md for your directive` and `--harness codex` prints `Read .codex/agents/quality-mgr.md for your directive`.
- [ ] In a repository with no `.atm-bd/` directory, a roster `qa` identity still gets `Read .claude/agents/quality-mgr.md for your directive` from `atm-bd instructions --harness claude`.

### Implementation Notes

Source: atm-bd role startup, final design v3, R2, R4 and R5, arch-ai for Rand Lee, 9 Dec 2026 (`~/.config/atm/share/sc-ai/atm-bd-startup-design-v3.md`); the session id comes from the hook JSON on stdin per msg 01M9DDA18TGKGBS0EJCFAVDYD3. Version 0.3.0 of this record was cut to three records, REQ-ABD-0043 to REQ-ABD-0045, per msg 01M9DFQCJCHSZH0WCA7C913ZJQ. Sibling records REQ-ABD-0044 and REQ-ABD-0045 are not listed under Related until they exist in the repository.