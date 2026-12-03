# Requirement: atm_bd.require() refuses an atm-bd below the floor, offline

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABD-0021: atm_bd.require() refuses an atm-bd below the floor, offline

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm_bd.require()` MUST refuse with the version mismatch error when the installed `atm_bd.__version__` is lower than the atm-bd floor it is given, by PEP 440 ordering.

**MUST NOT statements:**

- `atm_bd.require()` MUST NOT make a network call.

### Rationale

One error id and one remedy tell the agent exactly how to recover. Refusing only below the floor means an atm-bd upgrade never makes an extension refuse (Rand Lee, Q11: "don't create artificial failures"). The check is one version compare, so it adds nothing to the hook budget and works offline.

### Success Criteria

**Acceptance Criteria:**

- [ ] Call `atm_bd.require()` with a floor one version above `atm_bd.__version__` and verify it refuses with ErrorId ATM_BD_VERSION_MISMATCH and remedy `atm-bd upgrade`; call it with a floor equal to `atm_bd.__version__` and with a floor below it and verify it does not refuse; call it with `atm_bd.__version__` 1.10.0 and floor 1.9.0 and verify it does not refuse.
- [ ] Run `atm_bd.require()` with networking disabled (no route to any host) and verify it gives the same results as above.

### Dependencies

**Related:**

- ADR-ABD-0005

### Implementation Notes

Source: proposal 'no mixed versions of atm-bd and its extensions' (ab-lead, 2 Dec 2026, share/atm-bd/atm-bd-version-check.md), approved by arch-ai; Rand Lee 17:43 PT on 2 Dec 2026: install must require the latest atm-bd, and every skill must detect an out-of-date atm-bd and refuse until it is upgraded. Revised to the floor model by Rand Lee's Q11 ruling (2 Dec 2026): "hexide must be upgraded. don't create artificial failures. b) hexide should have a floor based on when it was created." The error id ATM_BD_VERSION_MISMATCH is approved.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0002
- ADR-ABD-0005