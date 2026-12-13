# Requirement: Prefer a repository template over a same-name package template

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0067: Prefer a repository template over a same-name package template

**Status:** Draft  

### Requirement Statement

Definitions: sc-compose is the CLI and Python package that renders templates; a drop-in registers a package resource folder with sc-compose.

**MUST statements:**

- When a repository contains a template with the same name as a template in an installed profile package, sc-compose MUST use the repository's template.

### Rationale

A8 relies on sc-compose repository-over-package precedence when a consumer repo customizes an installed template (ANC-138).

### Success Criteria

The acceptance check below passes against the installed package and repository layout.

**Acceptance Criteria:**

- [ ] In a scratch repository containing a same-name repository template and package template, render resolves to the repository template through both the sc-compose CLI and Python package entry point.

### Test Strategy

**Test Types:**

- CLI integration test
- Python API integration test

### Related Documents

A8 of the approved file-reorganization plan; anchor ANC-138.

**Architecture Decisions:**

- ADR-ABD-0007