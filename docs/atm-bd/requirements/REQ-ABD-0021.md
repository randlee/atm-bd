# Requirement: atm_bd.require() refuses an atm-bd outside the supported range, offline

**Status:** Superseded  
**Version:** 0.3.2  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  

---

## REQ-ABD-0021: atm_bd.require() refuses an atm-bd outside the supported range, offline

**Status:** Superseded  

### Requirement Statement

Superseded 2026-12-05 by REQ-ABD-0025. The statements and criteria below describe the superseded design and are kept for history; they do not impose a current start gate.

**MUST statements:**

- `atm_bd.require()` MUST refuse with the version mismatch error when the installed `atm_bd.__version__` is outside the supported range of the atm-bd floor it is given.

**MUST NOT statements:**

- `atm_bd.require()` MUST NOT make a network call.

### Rationale

One error id and one runnable remedy tell the agent exactly how to recover. The remedy is `atm-bd install <plugin> --repo <repo>`; use the plugin and repo from the installed record or phase config when known, and keep the placeholders when they are not known. Refusing only outside the supported range means an atm-bd upgrade within the same major version never makes an extension refuse (Rand Lee, Q11: "don't create artificial failures"); a new major version is a breaking change by semver (Rand Lee, Q28), so refusing it is not an artificial failure. The check is one version compare, so it adds nothing to the hook budget and works offline.

### Success Criteria

**Acceptance Criteria:**

- [ ] Call `atm_bd.require()` with a floor one version above `atm_bd.__version__` and verify it refuses with the version mismatch error and remedy `atm-bd install <plugin> --repo <repo>`, filling known context values and retaining placeholders for unknown values; call it with a floor equal to `atm_bd.__version__` and with a floor below it and verify it does not refuse; call it with `atm_bd.__version__` 1.10.0 and floor 1.9.0 and verify it does not refuse; call it with `atm_bd.__version__` 2.0.0 and floor 1.9.0 and verify it refuses with the same error and remedy.
- [ ] Run `atm_bd.require()` with networking disabled (no route to any host) and verify it gives the same results as above.

### Dependencies

**Related:**

- ADR-ABD-0005

### Implementation Notes

Source: proposal 'no mixed versions of atm-bd and its extensions' (ab-lead, 2 Dec 2026, share/atm-bd/atm-bd-version-check.md), approved by arch-ai; Rand Lee 17:43 PT on 2 Dec 2026: install must require the latest atm-bd, and every skill must detect an out-of-date atm-bd and refuse until it is upgraded. Revised to the floor model by Rand Lee's Q11 ruling (2 Dec 2026): "hexide must be upgraded. don't create artificial failures. b) hexide should have a floor based on when it was created." Revised to the supported range by Rand Lee's Q28 ruling (3 Dec 2026, 15:26 and 15:51): "we should use semver for breaking changes"; every repo with atm-bd, hexide-bd or a future extension must be upgraded to the most recent version when the machine's atm-bd upgrades, per repo. The version mismatch error was approved for the superseded design. Comparison uses PEP 440 ordering.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0002
- ADR-ABD-0005
