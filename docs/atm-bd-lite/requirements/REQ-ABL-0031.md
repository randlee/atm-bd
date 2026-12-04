# Requirement: The lite cron assigns a land bead only when the top stack layer's CI passes

**Status:** Draft  
**Version:** 0.1.1  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-04  
**Owner:** Rand Lee  

---

## REQ-ABL-0031: The lite cron assigns a land bead only when the top stack layer's CI passes

**Status:** Draft  

### Requirement Statement

**MUST NOT statements:**

- The lite cron MUST NOT run `atm task assign` for a land bead unless the CI checks of the top stack layer's head pass.

### Rationale

Landing merges the whole stack, so the land task is useful only when the stack top is green; assigning it earlier gives the lead a task it must refuse. atm-bd-lite keeps one tall stack with each dev or fix on its own layer, so the top stack layer's head carries every change of the sprint.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given a ready land bead with no ATM task and passing CI checks on the top stack layer's head, a cron pass runs `atm task assign` for the land bead.
- [ ] Given the same land bead with failing CI checks on the top stack layer's head, a cron pass does not run `atm task assign` for it.
- [ ] Given the same land bead with pending CI checks, or CI checks recorded for a head other than the top stack layer's head, a cron pass does not run `atm task assign` for it.
- [ ] LAND is not poured, and not assignable, while any dev, fix or QA bead in the phase is open.

### Dependencies

**Related:**

- REQ-ABL-0029
- REQ-ABL-0028

### Implementation Notes

Source: Rand Lee, 3 Dec 2026 15:42 (Q32): "LAND is assigned when top-of-stack CI is green." Note from the same ruling: atm-bd-lite has a tall stack with every dev/fix on its own layer; hexide-lite has one stack per wave and completes when the final wave completes. Version 0.1.1 records a settled rule, not a new decision: Rand Lee's rules as given in arch-ab's brief, "LAND is one per phase, poured only when a frozen wave's review produces no findings", and lite follows the same pattern (Rand Lee, 4 Dec 2026 14:40); confirmed by arch-ab, 4 Dec 2026 15:39 (abd-231). It is enforced by the graph: the land bead is blocked by the last wave's (sprint's) container, which bd closes only when every child is closed (abd-39g).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004
