# Requirement: Keep ATM task-assignment templates in the repository

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0068: Keep ATM task-assignment templates in the repository

**Status:** Draft  

### Requirement Statement

Definitions: sc-compose is the CLI and Python package that renders templates; a drop-in registers a package resource folder with sc-compose.

**MUST statements:**

- A profile skill or agent that calls atm task assign MUST pass a template path relative to the repository root that names a template file in the repository.

### Rationale

ATM does not read sc-compose drop-ins, so templates used by atm task assign remain repository files (ANC-123).

### Success Criteria

The acceptance check below passes against the installed package and repository layout.

**Acceptance Criteria:**

- [ ] For every atm task assign call in a profile skill or agent, the supplied template path is repository-root-relative and resolves to an existing repository file.

### Test Strategy

**Test Types:**

- CLI integration test
- Python API integration test

### Related Documents

A8 of the approved file-reorganization plan; anchor ANC-123.

**Architecture Decisions:**

- ADR-ABD-0007