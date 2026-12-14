# Requirement: Keep repository formula copies until drop-in support is tested

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-14  
**Owner:** Rand Lee  

---

## REQ-ABD-0066: Keep repository formula copies until drop-in support is tested

**Status:** Draft  

### Requirement Statement

Definitions: sc-compose is the CLI and Python package that renders templates; a drop-in registers a package resource folder with sc-compose.

**MUST statements:**

- Until sc-compose's drop-in support has been tested after its release, atm-bd install MUST keep writing a profile's formula files into `.atm-bd/<profile>/formulas/` or `.atm-bd/<profile-base>/formulas/`.

### Rationale

Keeping repository copies through the post-release support test avoids removing a working source before the new package source is verified (ANC-140). Version 0.2.0 narrows the statement to formula files: under the G7 install layout the assignment and close `.j2` templates live only in the profile's wheel and are not written into the repository, as REQ-ABD-0070 v0.2.0 requires. Source of the change: the G7 plan (`plan-final-reports-and-pinning.md`, "What stays copied in each harness folder"), implemented in phase rp sprint rp-3 (PR #355, merged in #361).

### Success Criteria

The acceptance check below passes against the installed package and repository layout.

**Acceptance Criteria:**

- [ ] Before the post-release drop-in support test is recorded as complete, installing or upgrading a profile leaves its formula files under `.atm-bd/<profile>/formulas/` or `.atm-bd/<profile-base>/formulas/`.

### Test Strategy

**Test Types:**

- CLI integration test
- Python API integration test

### Related Documents

A8 of the approved file-reorganization plan; anchor ANC-140; the G7 plan, "What stays copied in each harness folder"; REQ-ABD-0070.

**Architecture Decisions:**

- ADR-ABD-0007