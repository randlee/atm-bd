# Requirement: Every extension entry point calls atm_bd.require()

**Status:** Superseded  
**Version:** 0.3.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  

---

## REQ-ABD-0020: Every extension entry point calls atm_bd.require()

**Status:** Superseded  

### Requirement Statement

Superseded 2026-12-05 by REQ-ABD-0025. The statements below are kept for history.

**MUST statements:**

- Each extension entry point MUST pass its atm-bd floor to `atm_bd.require()`.

### Rationale

Checking at every hook, cron and skill entry point means an extension found beside an atm-bd older than its floor is refused at the next hook, while a newer atm-bd of the same major version is never refused.

### Success Criteria

**Acceptance Criteria:**

- [ ] For each hook, cron and skill entry point of each extension, run it with a stubbed `atm_bd.require()` that records its argument and verify it was called with the X.Y.Z of the extension wheel's `atm-bd>=X.Y.Z,<N.0.0` requirement, as in REQ-ABD-0018.

### Dependencies

**Related:**

- REQ-ABD-0025

### Implementation Notes

Source: proposal 'no mixed versions of atm-bd and its extensions' (ab-lead, 2 Dec 2026, share/atm-bd/atm-bd-version-check.md), approved by arch-ai; Rand Lee 17:43 PT on 2 Dec 2026: install must require the latest atm-bd, and every skill must detect an out-of-date atm-bd and refuse until it is upgraded. Revised to the floor model by Rand Lee's Q11 ruling (2 Dec 2026): "hexide must be upgraded. don't create artificial failures. b) hexide should have a floor based on when it was created."

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0006
