# Requirement: Name ATM task-assignment templates under the wheel's templates folder

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-14  
**Owner:** Rand Lee  

---

## REQ-ABD-0068: Name ATM task-assignment templates under the wheel's templates folder

**Status:** Draft  

### Requirement Statement

Definitions: sc-compose is the CLI and Python package that renders templates; a drop-in registers a package resource folder with sc-compose.

**MUST statements:**

- Each `atm task assign` call that the profile cron makes MUST name its assignment or close template by a path under `{{ templates }}`, the templates folder of the profile's wheel at the version that the profile's `SKILL.md` names.

### Rationale

ATM does not read sc-compose drop-ins, so `atm task assign` needs a real template path (ANC-123). Since version 0.2.0 the assignment and close `.j2` templates live only in the profile's wheel and are not written into the repository (REQ-ABD-0070 v0.2.0), so the profile cron passes `{{ templates }}` and names each template under that folder instead of by a repository path. Version 0.1.0 required a repository-root-relative path to a template file in the repository. Source of the change: the G7 plan (`plan-final-reports-and-pinning.md`, G7-3 and "What stays copied in each harness folder"), implemented in phase rp sprint rp-3 (PR #355, merged in #361).

### Success Criteria

The acceptance check below passes against the installed package and repository layout.

**Acceptance Criteria:**

- [ ] For every `atm task assign` call the profile cron makes, the template path lies under the `templates` folder of the profile wheel that the profile's `SKILL.md` version selects, and resolves to an existing file there.

### Test Strategy

**Test Types:**

- CLI integration test
- Python API integration test

### Related Documents

A8 of the approved file-reorganization plan; anchor ANC-123; G7-3 of the G7 plan; REQ-ABD-0070.

**Architecture Decisions:**

- ADR-ABD-0007