# Requirement: Compiler exit status

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0049: Compiler exit status

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When the compiler finds any issue, `atm-bd compile <profile>` MUST exit with status 1.

### Rationale

The compiler signals issues to its caller through its exit status.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given a profile that produces a compiler issue, verify that the command exits with status 1.

### Dependencies

**Related:**

- REQ-ABD-0047

### Implementation Notes

Source: Rand's bead `abd-l7i`, input (7): “compiler exits 1 on any issue”.

### Related Documents

**Requirements:**

- REQ-ABD-0047
