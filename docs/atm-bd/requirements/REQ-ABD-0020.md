# Requirement: Every extension entry point calls atm_bd.require()

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABD-0020: Every extension entry point calls atm_bd.require()

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each extension entry point MUST pass its declared version to `atm_bd.require()`.

### Rationale

Checking at every hook, cron and skill entry point means a pip upgrade of only atm-bd or only the extension is refused at the next hook, so mixed versions never run.

### Success Criteria

**Acceptance Criteria:**

- [ ] For each hook, cron and skill entry point of each extension, run it with a stubbed `atm_bd.require()` that records its argument and verify it was called with the declared version of the installed SKILL.md.

### Dependencies

**Related:**

- ADR-ABD-0005

### Implementation Notes

Source: proposal 'no mixed versions of atm-bd and its extensions' (ab-lead, 2 Dec 2026, share/atm-bd/atm-bd-version-check.md), approved by arch-ai; Rand Lee 17:43 PT on 2 Dec 2026: install must require the latest atm-bd, and every skill must detect an out-of-date atm-bd and refuse until it is upgraded.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0002
- ADR-ABD-0005