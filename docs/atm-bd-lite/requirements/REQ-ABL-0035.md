# Requirement: A dev, fix or land completed close needs a 40-hex close sha

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABL-0035: A dev, fix or land completed close needs a 40-hex close sha

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When the close sha of a completed close of a bead labelled stage:dev, stage:fix or stage:land is not 40 lowercase hexadecimal characters, the close hook MUST answer refused with FIX_EVIDENCE.

### Rationale

A dev, fix or land close names the commit it produced; a value that is not a full commit sha cannot be followed by QA or land. The hook checks only the format, which keeps the close within its time limit.

### Success Criteria

**Acceptance Criteria:**

- [ ] A completed close of a stage:dev bead with template value head set to 40 lowercase hex characters is not refused with FIX_EVIDENCE.
- [ ] A completed close of a stage:fix bead with neither head nor sha is refused with FIX_EVIDENCE.
- [ ] A completed close of a stage:land bead whose sha is 39 hex characters is refused with FIX_EVIDENCE.

### Dependencies

**Related:**

- REQ-ABL-0036
- REQ-ABD-0010

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026, relayed by arch-ai: records describe the one implementation that compiles; the close-hook rules of the deprecated shared records are rehomed only where lite's own task.close hook implements them. Rehomed in part from REQ-ABD-0010: lite checks the sha's format only; whether the sha is a commit in the local repository is not checked by any profile. Implemented at plugins/atm-bd-lite/scripts/atm-bd-task-hook-impl.py:29 (pattern), plugins/atm-bd-lite/scripts/atm-bd-task-hook-impl.py:62-69 (values from the Template message source, explicit values over var-file values, head before sha).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003