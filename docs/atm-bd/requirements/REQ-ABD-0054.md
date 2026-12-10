# Requirement: Fenced transaction evidence

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0054: Fenced transaction evidence

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm-bd compile <profile>` MUST take each fenced task command as transaction evidence.

**MUST NOT statements:**

- `atm-bd compile <profile>` MUST NOT take prose as transaction evidence.

### Rationale

Fenced task commands provide transaction evidence; prose does not.

### Success Criteria

**Acceptance Criteria:**

- [ ] Verify that the compiler takes fenced task commands as transaction evidence.
- [ ] Add prose describing a transaction and verify that the compiler does not take the prose as transaction evidence.

### Dependencies

**Related:**

- REQ-ABD-0040
- REQ-ABD-0053

### Implementation Notes

Source: Rand's bead `abd-l7i`, input (2): “Assign/close are fenced 'atm task assign --template' / 'atm task close --template'; prose is not evidence.” The owner defined fenced task command to include both command forms.

### Related Documents

**Requirements:**

- REQ-ABD-0040
- REQ-ABD-0053
