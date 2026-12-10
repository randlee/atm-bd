# Requirement: Profile transaction sources

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0053: Profile transaction sources

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm-bd compile <profile>` MUST derive an edge from each formula step transaction.
- `atm-bd compile <profile>` MUST derive edges from fenced commands in templates and role prompts.

### Rationale

A profile graph represents transactions from formula steps and fenced commands.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given formula steps, verify that the compiler derives an edge from each formula step transaction.
- [ ] Given fenced commands in templates and role prompts, verify that the compiler derives edges from them.

### Dependencies

**Related:**

- REQ-ABD-0040

### Implementation Notes

Source: Rand's bead `abd-l7i`, input (1), and the owner clarification defining a formula step transaction: “an edge from one formula [[steps]] entry carrying its assignee, its stage: label and its metadata.template”.

### Related Documents

**Requirements:**

- REQ-ABD-0040
