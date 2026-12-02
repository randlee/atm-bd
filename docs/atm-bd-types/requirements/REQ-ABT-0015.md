# Requirement: Close evidence JSON encoding

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABT-0015: Close evidence JSON encoding

**Status:** Draft  

### Requirement Statement

Definitions: Close evidence is one of the typed Layer, QaPass, QaFail, or Merged evidence variants. Journal-format JSON is compact JSON whose object keys are sorted and whose characters at or above U+007F are represented as lowercase JSON Unicode escapes of their UTF-16 code units.

**MUST statements:**

- `encode_evidence` MUST produce journal-format JSON for close evidence.

### Rationale

The encoding matches the existing beads journal format.

### Success Criteria

The serialized output for close evidence is compact, its object keys are sorted, and characters at or above U+007F use lowercase JSON Unicode escapes of their UTF-16 code units.
