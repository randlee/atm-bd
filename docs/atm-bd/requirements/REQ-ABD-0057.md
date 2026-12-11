# Requirement: Compiler report value-set sub-graphs

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0057: Compiler report value-set sub-graphs

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- The compiler report MUST show the value-set sub-graphs of one template as expandable sub-graphs that branch from the fork in a single graph.
- The compiler report MUST label the branch to each value-set sub-graph with its branch condition.

### Rationale

One graph per template shows where its value sets branch and why: the branch condition tells the reader which variable values lead to each sub-graph, and the reader expands each sub-graph on demand.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given a template with two value sets, open the compiler report and verify that it shows one graph whose two sub-graphs branch from the fork and can be expanded.
- [ ] Given value sets `default` and `with_fixes` that differ in one template variable, verify that the branch to each sub-graph is labelled with that variable and the set's value for it.

### Dependencies

**Related:**

- REQ-ABD-0052
- REQ-ABD-0056

### Implementation Notes

Source: Rand's ruling D-CMP-4 (the report shows one graph with the branch and expandable sub-graphs); Rand's ruling of 2026-12-10 15:55 that the branch is labelled with the branch condition, replacing the value-set-name label proposed by ab-lead.

### Related Documents

**Requirements:**

- REQ-ABD-0052
- REQ-ABD-0056
