# Requirement: A profile registers roles only in its installed roles.toml

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-09  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0046: A profile registers roles only in its installed roles.toml

**Status:** Draft  

### Requirement Statement

A profile registers roles in its installed package. The former harness-copy statement is superseded by [the role reference](../../../.claude/skills/atm-bd-profile-authoring/references/role.md).

**MUST statements:**

- A profile MUST register its roles, under any role name, only in the `[roles]` table of its installed package's `assets/roles.toml`.


### Rationale

One registration place means atm-bd recognizes a profile's role registrations from the installed package's `[roles]` table. The role-file location is governed separately by REQ-ABD-0069. A profile may add roles that no other profile or atm-bd default has. Historical rationale for the superseded copy rule: role files must be in the repository so that every harness can read them, so install copies each one into every harness's roles directory.

### Success Criteria

**Acceptance Criteria:**

- [ ] For a role registered only in the profile's installed `assets/roles.toml` `[roles]` table, atm-bd recognizes that role registration from the table.
- [ ] **Superseded:** After `atm-bd install` into a fresh repository, each role file listed in the profile's `[roles]` table exists, byte-identical to the installed package's copy, in `.claude/roles/`, `.codex/roles/` and `.cursor/roles/`.

### Dependencies

**Related:**

- REQ-ABD-0043
- REQ-ABD-0044
- REQ-ABD-0045

### Implementation Notes

Source: atm-bd role startup, final design v3, arch-ai for Rand Lee, 9 Dec 2026 (`~/.config/atm/share/sc-ai/atm-bd-startup-design-v3.md`), and Rand's final ruling relayed in msg 01M9DFSTR180KJW24B62ET0T2F (record R4). Historical, now superseded, copy-rule provenance: superseded for role-file copying by Rand Lee's ruling of 10 Dec 2026 (18:19), relayed by arch-ai: role files must be in the repository, and `atm-bd install` copies each file listed in the profile's `roles.toml` `[roles]` into `.claude/roles/`, `.codex/roles/` and `.cursor/roles/`.

The per-harness copy rule for role files listed in `roles.toml` and its acceptance criterion are superseded by REQ-ABD-0069's role-file location requirement.
