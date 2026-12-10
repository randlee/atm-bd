# Requirement: Compiler value-set rendering

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0056: Compiler value-set rendering

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm-bd compile <profile>` MUST render each value set in a template's `examples` header to its own sub-graph.

**MUST NOT statements:**

- `atm-bd compile <profile>` MUST NOT check whether a template's value sets cover every fork of that template.

### Rationale

An author writes one value set for each fork they choose to show; which forks to show is the author's decision, so the compiler does not judge coverage.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given a template whose `examples` header has two value sets, verify that the compiler produces two sub-graphs, one from each value set.
- [ ] Given a template with a fork that no value set selects, verify that the compiler reports no coverage error or warning.

### Dependencies

**Related:**

- REQ-ABD-0048
- REQ-ABD-0057

### Implementation Notes

Source: Rand's rulings D-CMP-2 (several named value sets, one per fork the author chooses; the author decides, no coverage check) and D-CMP-3 (each value set renders to its own sub-graph).

### Related Documents

**Requirements:**

- REQ-ABD-0048
- REQ-ABD-0057
