# Requirement: FIX_EVIDENCE refusal fix

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABT-0022: FIX_EVIDENCE refusal fix

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- For hook task.close and error identifier FIX_EVIDENCE, the fix function MUST return a Fix.

### Rationale

FIX_EVIDENCE is the refusal HookRequest::fix_evidence gives when the dev or fix agent's close report lacks one valid fix block (REQ-ABT-0021). Its Fix tells the agent how to close again, as the QA_VERDICT row does for QA.

### Success Criteria

**Acceptance Criteria:**

- [ ] Verify FIX_EVIDENCE is the code of an ErrorId variant.
- [ ] Call fix with task.close and FIX_EVIDENCE and verify the result is a Fix.

### Dependencies

**Requires:**

- REQ-ABT-0006
- REQ-ABT-0021

### Implementation Notes

Source: hex-lead's schema.md on hexide-bd PR #19: ErrorId::FixEvidence = "FIX_EVIDENCE", with a fix row: close with --stdin and one block {"fixed": "<sha>"} or {"not_reproducible": "<text>"}. Error id approved by ab-lead.
