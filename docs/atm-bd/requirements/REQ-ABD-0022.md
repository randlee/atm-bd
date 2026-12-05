# Requirement: atm-bd-lite makes no atm-bd version check

**Status:** Superseded  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABD-0022: atm-bd-lite makes no atm-bd version check

**Status:** Superseded  

### Requirement Statement

Superseded 2026-12-05 by REQ-ABD-0025. The statements below are kept for history.

**MUST NOT statements:**

- atm-bd-lite MUST NOT call `atm_bd.require()`.

### Rationale

atm-bd-lite ships inside the atm-bd wheel, so its version always equals the installed atm-bd and the check could never fail.

### Success Criteria

**Acceptance Criteria:**

- [ ] Search the atm-bd-lite skill, hooks and cron for calls to `atm_bd.require` and verify there are none.

### Dependencies

**Related:**

- REQ-ABD-0025

### Implementation Notes

Source: proposal 'no mixed versions of atm-bd and its extensions' (ab-lead, 2 Dec 2026, share/atm-bd/atm-bd-version-check.md), approved by arch-ai; Rand Lee 17:43 PT on 2 Dec 2026: install must require the latest atm-bd, and every skill must detect an out-of-date atm-bd and refuse until it is upgraded. Revised to the floor model by Rand Lee's Q11 ruling (2 Dec 2026): "hexide must be upgraded. don't create artificial failures. b) hexide should have a floor based on when it was created."

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0006
