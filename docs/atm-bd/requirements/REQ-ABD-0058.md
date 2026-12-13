# Requirement: Install records a checksum for each copied role file

**Status:** Superseded  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0058: Install records a checksum for each copied role file

**Status:** Superseded  

### Requirement Statement

This requirement is superseded by REQ-ABD-0069 for repository role-file placement. Its statement and acceptance criteria below are retained as historical context.

Install records a checksum for each role file it copies into the repository, so a changed copy can be found.

**MUST statements:**

- `atm-bd install` MUST record, in `.atm-bd/installed.toml`, a checksum of each role file copy it writes.

### Rationale

Role file copies are installed files like references, so they get checksums in `.atm-bd/installed.toml` the same way. With a checksum, a rerun of install can report a copy that was changed as drift.

### Success Criteria

**Acceptance Criteria:**

- [ ] After `atm-bd install` into a fresh repository, `.atm-bd/installed.toml` holds, in the profile's `sha256` table, one entry for each role file copy in `.claude/roles/`, `.codex/roles/` and `.cursor/roles/`: its repository-relative path mapped to the sha256 of its content.
- [ ] After a role file copy is modified, rerunning `atm-bd install` prints `<path> was edited locally; replaced.` for that copy and replaces it with the package copy.

### Dependencies

**Related:**

- REQ-ABD-0046
- REQ-ABD-0036

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026 (18:19), relayed by arch-ai: role files must be in the repository, `atm-bd install` copies each file listed in the profile's `roles.toml` `[roles]` into `.claude/roles/`, `.codex/roles/` and `.cursor/roles/`, and gives them checksums in `installed.toml` like references, so they are reported as drift on rerun.
