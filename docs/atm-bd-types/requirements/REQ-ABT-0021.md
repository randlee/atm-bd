# Requirement: Typed fix evidence in the close report

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABT-0021: Typed fix evidence in the close report

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When the inline close report contains exactly one fix block, HookRequest::fix_evidence MUST return the FixEvidence that the fix block names.
- When the inline close report does not contain exactly one fix block, HookRequest::fix_evidence MUST return a refusal with error identifier FIX_EVIDENCE.

### Rationale

Close hooks must not parse close-reason text; the dev or fix agent sends its evidence as typed data. The fix block follows the QA verdict block: one fenced JSON block in the inline close report, read the same way as verdict(), with unknown keys rejected (RawFix uses deny_unknown_fields). The hook does not check the sha against the repository; commit and path checks belong to QA.

### Success Criteria

**Acceptance Criteria:**

- [ ] A close request whose inline report holds one block {"fixed": "<sha>"} returns FixEvidence::Fixed with that sha.
- [ ] A close request whose inline report holds one block {"not_reproducible": "<text>"} returns FixEvidence::NotReproducible with that text.
- [ ] A close request with no fix block, two fix blocks, or a block with an extra key returns a refusal with error identifier FIX_EVIDENCE.

### Dependencies

**Requires:**

- REQ-ABT-0011
- REQ-ABT-0022

### Implementation Notes

Source: Rand 2 Dec (bead abd-bbz) and hex-lead's schema.md on hexide-bd PR #19 (design/close-hook-flow, docs/hexide-lite/close-hook-flow/schema.md). Names are fixed by that schema because hexide-lite imports them: in wire.rs, RawFix is serde untagged with deny_unknown_fields, variants Fixed { fixed: String } and NotReproducible { not_reproducible: String }; in hook.rs beside QaPass and QaFail, FixEvidence { Fixed(Sha), NotReproducible(String) }; HookRequest::fix_evidence(&self) -> Result<FixEvidence, Refusal>. Python exposes FixEvidence with .sha and .not_reproducible, like QaPass.
