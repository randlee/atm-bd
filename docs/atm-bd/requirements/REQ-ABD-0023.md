# Requirement: atm_bd.require() never refuses an atm-bd inside the supported range

**Status:** Superseded  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  

---

## REQ-ABD-0023: atm_bd.require() never refuses an atm-bd inside the supported range

**Status:** Superseded  

### Requirement Statement

Superseded 2026-12-05 by REQ-ABD-0025. The statements below are kept for history.

**MUST NOT statements:**

- `atm_bd.require()` MUST NOT refuse when the installed `atm_bd.__version__` is inside the supported range of its atm-bd floor.

### Rationale

An atm-bd upgrade within the same major version must never make an installed extension refuse, so a newer atm-bd of that major is accepted (Rand Lee, Q11: "don't create artificial failures"). A newer major version is a breaking change by semver (Rand Lee, Q28) and is refused by REQ-ABD-0021.

### Success Criteria

**Acceptance Criteria:**

- [ ] Call `atm_bd.require()` with a floor equal to `atm_bd.__version__` and with a floor one version below it and verify neither call refuses; call it with `atm_bd.__version__` 1.10.0 and floor 1.9.0 and verify it does not refuse; call it with `atm_bd.__version__` 1.99.0 and floor 1.9.0 and verify it does not refuse.

### Dependencies

**Related:**

- ADR-ABD-0005
- REQ-ABD-0021

### Implementation Notes

Source: Rand Lee's Q11 ruling (2 Dec 2026): "hexide must be upgraded. don't create artificial failures. b) hexide should have a floor based on when it was created." Narrowed from "at or above the floor" to the supported range by Rand Lee's Q28 ruling (3 Dec 2026, 15:26 and 15:51): "we should use semver for breaking changes"; every repo with atm-bd, hexide-bd or a future extension must be upgraded to the most recent version when the machine's atm-bd upgrades, per repo. Comparison uses PEP 440 ordering, as in REQ-ABD-0021.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0002
- ADR-ABD-0005
