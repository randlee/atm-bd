# Requirement: Parse merge evidence

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABT-0005: Parse merge evidence

**Status:** Draft  

### Requirement Statement

Definitions: A close report is the inline report attached to an ATM task close request. A fenced JSON object is a JSON object enclosed by triple-backtick delimiters. A merge SHA is a 40-character hexadecimal commit identifier. Merge evidence is a Merged value containing a merge SHA. HookRequest::merged is the method that reads merge evidence from a close report.

**MUST statements:**

- When a close report contains exactly one fenced JSON object and that object has a merged field containing a merge SHA, HookRequest::merged MUST return merge evidence containing that merge SHA.

### Rationale

A land close supplies the merge commit as evidence.

### Success Criteria

**Acceptance Criteria:**

- [ ] A close report containing one fenced JSON object with a 40-character hexadecimal merged field produces merge evidence containing that value.

### Implementation Notes

Current crate 0.4.0 parses evidence; the consuming hook owns the close write and reply.
