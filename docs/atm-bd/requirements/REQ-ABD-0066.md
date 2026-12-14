# Requirement: Keep repository formula and template copies until drop-in support is tested

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0066: Keep repository formula and template copies until drop-in support is tested

**Status:** Draft  

### Requirement Statement

Definitions: sc-compose is the CLI and Python package that renders templates; a drop-in registers a package resource folder with sc-compose.

**MUST statements:**

- Until sc-compose's drop-in support has been tested after its release, atm-bd install MUST keep writing repository copies of formula and template files.

### Rationale

Keeping repository copies through the post-release support test avoids removing a working source before the new package source is verified (ANC-140).

### Success Criteria

The acceptance check below passes against the installed package and repository layout.

**Acceptance Criteria:**

- [ ] Before the post-release drop-in support test is recorded as complete, installing or upgrading a profile leaves repository copies of its formula and template files.

### Test Strategy

**Test Types:**

- CLI integration test
- Python API integration test

### Related Documents

A8 of the approved file-reorganization plan; anchor ANC-140.

**Architecture Decisions:**

- ADR-ABD-0007