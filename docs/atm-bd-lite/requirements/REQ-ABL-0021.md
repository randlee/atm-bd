# Requirement: Lite's verify_dev_evidence requires one layer block

**Status:** Superseded
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0021: Lite's verify_dev_evidence requires one layer block

Superseded 2026-12-06: Lite's close hook follows H8 and no longer validates layer evidence.

**Status:** Superseded

### Requirement Statement

**MUST statements:**

- When the inline close report of a completed close does not contain exactly one layer block, lite's verify_dev_evidence MUST return a refusal with STACK_NOT_RECORDED.

**MUST NOT statements:**

- Lite's verify_dev_evidence MUST NOT refuse a completed close because the values of its layer block differ from the stack bead's layers.

### Rationale

The dev or fix agent states the stack layer it recorded in a fixed format, next to its fix block. The hook checks the format only and does not verify the content; requiring the line is what keeps agents honest. The format mirrors one entry of the stack bead's layers ({branch, base, head, pr}): layer is the entry's 1-based position in layers, base is its base branch and head is its head commit sha. STACK_NOT_RECORDED is reused because the close does not record its stack layer.

### Success Criteria

**Acceptance Criteria:**

- [ ] A completed close whose inline close report holds the fix block and one block {"layer": 2, "base": "feature/x", "head": "<40 lowercase hex>"} is not refused with STACK_NOT_RECORDED by lite's verify_dev_evidence.
- [ ] A completed close whose inline close report has no layer block, two layer blocks, a head that is not 40 lowercase hex characters, a layer that is not a positive integer, or an extra key is refused with STACK_NOT_RECORDED.
- [ ] A completed close whose layer block is well formed but names a layer, base or head that the stack bead does not record is not refused with STACK_NOT_RECORDED.

### Dependencies

**Related:**

- REQ-ABD-0012
- REQ-ABT-0021

### Implementation Notes

Source: Rand Lee, 2 Dec 2026 15:01 PT, relayed by arch-ai: "(4) Stack evidence: atm-bd-lite's dev close must carry the stack-bead layer line (layer, base, head sha) in a fixed format. The hook checks the FORMAT only and doesn't verify the content; requiring it is what keeps agents honest." Example layer block, one fenced JSON block in the inline close report: {"layer": 2, "base": "feature/x", "head": "0123456789abcdef0123456789abcdef01234567"}.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003
