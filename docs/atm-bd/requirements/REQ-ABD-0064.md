# Requirement: Register installed profile templates and formulas with sc-compose

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0064: Register installed profile templates and formulas with sc-compose

**Status:** Draft  

### Requirement Statement

Definitions: sc-compose is the CLI and Python package that renders templates; a drop-in registers a package resource folder with sc-compose.

**MUST statements:**

- When atm-bd install installs or upgrades a profile, it MUST write atm-bd.toml containing the sc-compose drop-in registrations.
- The install or upgrade MUST write one sc-compose drop-in per installed profile, registering that profile package's template and formula folders.

### Rationale

A8 chooses atm-bd.toml and one package-folder registration per installed profile as the sc-compose discovery path (ANC-137). The separate package-reference capability is captured in REQ-ABD-0065 (ANC-139).

### Success Criteria

The acceptance check below passes against the installed package and repository layout.

**Acceptance Criteria:**

- [ ] Installing or upgrading a profile writes atm-bd.toml containing sc-compose drop-in registrations.
- [ ] For every installed profile, its drop-in registers that profile package’s template and formula folders.

### Test Strategy

**Test Types:**

- CLI integration test
- Python API integration test

### Related Documents

A8 of the approved file-reorganization plan; anchor ANC-137.

**Architecture Decisions:**

- ADR-ABD-0007