# Requirement: Allow sc-compose renders to reference installed package files

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0065: Allow sc-compose renders to reference installed package files

**Status:** Draft  

### Requirement Statement

Definitions: sc-compose is the CLI and Python package that renders templates; a drop-in registers a package resource folder with sc-compose.

**MUST statements:**

- The sc-compose CLI and Python package MUST allow rendered formula and template files to be referenced from an installed profile package instead of a repository copy.

### Rationale

A8 uses the installed package as a resource source when sc-compose renders a formula or template (ANC-139). The package folders are registered by REQ-ABD-0064 (ANC-137).

### Success Criteria

The acceptance check below passes against the installed package and repository layout.

**Acceptance Criteria:**

- [ ] With a profile package folder registered by a drop-in and no repository copy of a template, both the sc-compose CLI and Python render entry points can render that package template.

### Test Strategy

**Test Types:**

- CLI integration test
- Python API integration test

### Related Documents

A8 of the approved file-reorganization plan; anchor ANC-139.

**Architecture Decisions:**

- ADR-ABD-0007