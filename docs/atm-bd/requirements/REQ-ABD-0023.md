# Requirement: atm_bd.require() never refuses an atm-bd at or above the floor

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABD-0023: atm_bd.require() never refuses an atm-bd at or above the floor

**Status:** Draft  

### Requirement Statement

**MUST NOT statements:**

- `atm_bd.require()` MUST NOT refuse when the installed `atm_bd.__version__` is equal to or newer than its atm-bd floor.

### Rationale

An atm-bd upgrade must never make an installed extension refuse, so a newer atm-bd than the extension was built for is accepted (Rand Lee, Q11: "don't create artificial failures").

### Success Criteria

**Acceptance Criteria:**

- [ ] Call `atm_bd.require()` with a floor equal to `atm_bd.__version__` and with a floor one version below it and verify neither call refuses; call it with `atm_bd.__version__` 1.10.0 and floor 1.9.0 and verify it does not refuse.

### Dependencies

**Related:**

- ADR-ABD-0005
- REQ-ABD-0021

### Implementation Notes

Source: Rand Lee's Q11 ruling (2 Dec 2026): "hexide must be upgraded. don't create artificial failures. b) hexide should have a floor based on when it was created." Comparison uses PEP 440 ordering, as in REQ-ABD-0021.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0002
- ADR-ABD-0005
