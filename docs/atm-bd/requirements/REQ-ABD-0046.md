# Requirement: A profile registers roles only in its installed roles.toml

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-09  
**Last Updated:** 2026-12-09  
**Owner:** Rand Lee  

---

## REQ-ABD-0046: A profile registers roles only in its installed roles.toml

**Status:** Draft  

### Requirement Statement

A profile's roles are registered in one place, its installed package's `assets/roles.toml`, and installation leaves no role file in the repository.

**MUST statements:**

- A profile MUST register its roles, under any role name, only in the `[roles]` table of its installed package's `assets/roles.toml`.

**MUST NOT statements:**

- `atm-bd install` MUST NOT copy a role file into the repository.

### Rationale

One registration place means atm-bd reads a profile's roles from the installed package and nowhere else, and a profile may add roles that no other profile or atm-bd default has. Role files stay in the installed package, so the repository holds no copy that can drift from the package.

### Success Criteria

**Acceptance Criteria:**

- [ ] For a role registered only in the profile's installed `assets/roles.toml` `[roles]` table, atm-bd reads that role and its file from that `roles.toml`.
- [ ] After `atm-bd install` into a fresh repository, no role file exists anywhere in the repository, including the harness directories `.claude/`, `.codex/` and `.cursor/`.

### Dependencies

**Related:**

- REQ-ABD-0043
- REQ-ABD-0044
- REQ-ABD-0045

### Implementation Notes

Source: atm-bd role startup, final design v3, arch-ai for Rand Lee, 9 Dec 2026 (`~/.config/atm/share/sc-ai/atm-bd-startup-design-v3.md`), and Rand's final ruling relayed in msg 01M9DFSTR180KJW24B62ET0T2F (record R4).