# Requirement: Install records a checksum for each copied role file

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0058: Install records a checksum for each copied role file

**Status:** Draft  

### Requirement Statement

Install records a checksum for each role file it copies into the repository, so a changed copy can be found and the copies can be removed.

**MUST statements:**

- `atm-bd install` MUST record, in `.atm-bd/installed.toml`, a checksum of each role file copy it writes.

### Rationale

Role file copies are installed files like references, so they get checksums in `.atm-bd/installed.toml` the same way. With a checksum, a rerun of install can report a copy that was changed as drift, and uninstall can find every copy to remove it.

### Success Criteria

**Acceptance Criteria:**

- [ ] After `atm-bd install` into a fresh repository, `.atm-bd/installed.toml` holds one checksum entry for each role file copy in `.claude/roles/`, `.codex/roles/` and `.cursor/roles/`, recorded the same way as the checksums of references.
- [ ] After a role file copy is modified, rerunning `atm-bd install` reports that copy as drift.
- [ ] After `atm-bd install` then uninstall, no role file copy remains in `.claude/roles/`, `.codex/roles/` or `.cursor/roles/`.

### Dependencies

**Related:**

- REQ-ABD-0046
- REQ-ABD-0036

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026 (18:19), relayed by arch-ai: role files must be in the repository, `atm-bd install` copies each file listed in the profile's `roles.toml` `[roles]` into `.claude/roles/`, `.codex/roles/` and `.cursor/roles/`, and gives them checksums in `installed.toml` like references, so they are reported as drift on rerun and removed on uninstall.
