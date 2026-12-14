# Requirement: Compiler report output

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0052: Compiler report output

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm-bd compile <profile>` MUST write the compiler report to `site/reports/v<version>/<profile>/` in the repository holding the profile source, where `version` is the value of that repository’s `[project].version`.
- `atm-bd compile <profile>` MUST render the compiler report from reviewed stage templates.

### Rationale

The compiler report stays with the profile source and uses reviewed stage templates.

### Success Criteria

**Acceptance Criteria:**

- [ ] Compile a profile and verify the compiler report is `compiler.html`, one HTML page holding all three stages, and `compiler.json` in `site/reports/v<version>/<profile>/` in the repository holding the profile source, where `version` is the value of that repository’s `[project].version`.
- [ ] Verify that the compiler renders the report from reviewed stage templates.

### Dependencies

**Related:**

- REQ-ABD-0047

### Implementation Notes

Source: Rand's bead `abd-l7i`, input (6), and owner clarification: the report is `compiler.html`, one HTML page holding all three stages, and `compiler.json` (Rand, 10 Dec 22:49: one page, no XHTML panels); the compiler writes it to `site/reports/v<version>/<profile>/` in the repository holding the profile source, where `<version>` is the value of that repository’s `[project].version`, using reviewed stage templates.

### Related Documents

**Requirements:**

- REQ-ABD-0047
