# Requirement: The base directive line names the role's agent file

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-09  
**Last Updated:** 2026-12-09  
**Owner:** Rand Lee  

---

## REQ-ABD-0044: The base directive line names the role's agent file

**Status:** Draft  

### Requirement Statement

`atm-bd instructions --harness <harness>` prints one directive line naming the agent file for the identity's roster role.

**MUST statements:**

- For an identity with roster role <role>, it MUST print `Read .<harness>/agents/<agent>.md for your directive`, where <agent> is `quality-mgr` when <role> is `qa` and is <role> otherwise.

### Rationale

An agent starting a session needs to know which directive file to read for its roster role. The `qa` role's directive lives in `quality-mgr.md`, so that role maps to `quality-mgr`; every other role's file carries the role's own name. The line does not depend on any `.atm-bd/` state, so an agent gets its directive even in a repository with no `.atm-bd/` directory.

### Success Criteria

**Acceptance Criteria:**

- [ ] For a roster `qa` identity with no phase active, `atm-bd instructions --harness claude` prints `Read .claude/agents/quality-mgr.md for your directive`.
- [ ] For a roster `dev` identity, `atm-bd instructions --harness claude` prints `Read .claude/agents/dev.md for your directive`.
- [ ] For a roster `qa` identity, `atm-bd instructions --harness claude` prints `Read .claude/agents/quality-mgr.md for your directive` and `atm-bd instructions --harness codex` prints `Read .codex/agents/quality-mgr.md for your directive`.
- [ ] In a repository with no `.atm-bd/` directory, for a roster `qa` identity, `atm-bd instructions --harness claude` still prints `Read .claude/agents/quality-mgr.md for your directive`.

### Dependencies

**Related:**

- REQ-ABD-0043

### Implementation Notes

Source: atm-bd role startup, final design v3, arch-ai for Rand Lee, 9 Dec 2026 (`~/.config/atm/share/sc-ai/atm-bd-startup-design-v3.md`), and Rand's final ruling relayed in msg 01M9DFSTR180KJW24B62ET0T2F (record R2). In the statement, "it" is `atm-bd instructions --harness <harness>`.