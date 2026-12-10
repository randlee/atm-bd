# Requirement: Compiler rendering and report

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0048: Compiler rendering and report

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Before reading its steps, `atm-bd compile <profile>` MUST render each Jinja template formula file (`*.formula.toml.j2`) with `sc-compose` using that formula’s examples front matter.

### Rationale

The compiler renders Jinja formula templates using their examples before reading the formula steps.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given a `*.formula.toml.j2` formula with examples front matter, verify that the compiler renders it with sc-compose using those examples before reading its steps.

### Dependencies

**Related:**

- REQ-ABD-0040

### Implementation Notes

Source: Rand’s bead `abd-l7i`, input (4), as clarified by the owner and arch-ai: “renders each formula file that is a Jinja template (*.formula.toml.j2) with sc-compose, using that formula’s examples front matter, before reading its steps.”

### Related Documents

**Requirements:**

- REQ-ABD-0040
