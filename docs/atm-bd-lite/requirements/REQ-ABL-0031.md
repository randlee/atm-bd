# Requirement: The lite cron assigns a land bead only when the top stack layer's CI passes

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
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

### Dependencies

**Related:**

- REQ-ABL-0029
- REQ-ABL-0028

### Implementation Notes

Source: Rand Lee, 3 Dec 2026 15:42 (Q32): "LAND is assigned when top-of-stack CI is green." Note from the same ruling: atm-bd-lite has a tall stack with every dev/fix on its own layer; hexide-lite has one stack per wave and completes when the final wave completes.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004
