# Requirement: The lite cron assigns a land bead only when the top stack layer's CI passes

**Status:** Deprecated  
**Version:** 0.3.0  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABL-0031: The lite cron assigns a land bead only when the top stack layer's CI passes

**Status:** Deprecated  

### Requirement Statement

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by the coordinator): records describe the one implementation that compiles, and no code is written to match old records. The lite dispatcher reads no stack and checks no CI before assigning a land bead (Rand Lee 10:57 and 11:10); the phase lead lands. Not implemented by any profile. The statements below are kept for history.

**MUST NOT statements:**

- The lite cron MUST NOT run `atm task assign` for a land bead unless the CI checks of the top stack layer's head pass.
- The land bead MUST NOT be assigned while any dev, fix, QA or finding bead in the phase is open.

### Rationale

Landing merges the whole stack, so the land task is useful only when the stack top is green; assigning it earlier gives the lead a task it must refuse. atm-bd-lite keeps one tall stack with each dev or fix on its own layer, so the top stack layer's head carries every change of the sprint.

### Success Criteria

**Acceptance Criteria:**

- [ ] Given a ready land bead with no ATM task and passing CI checks on the top stack layer's head, a cron pass runs `atm task assign` for the land bead.
- [ ] Given the same land bead with failing CI checks on the top stack layer's head, a cron pass does not run `atm task assign` for it.
- [ ] Given the same land bead with pending CI checks, or CI checks recorded for a head other than the top stack layer's head, a cron pass does not run `atm task assign` for it.
- [ ] LAND is not poured, and not assignable, while any dev, fix, QA or finding bead in the phase is open.

### Dependencies

**Related:**

- REQ-ABL-0029
- REQ-ABL-0028

### Implementation Notes

Source: Rand Lee, 3 Dec 2026 15:42 (Q32): "LAND is assigned when top-of-stack CI is green." Note from the same ruling: atm-bd-lite has a tall stack with every dev/fix on its own layer; hexide-lite has one stack per wave and completes when the final wave completes. Version 0.2.0 records a settled rule, not a new decision: Rand Lee's rules as given in arch-ab's brief, "LAND is one per phase, poured only when a frozen wave's review produces no findings", and lite follows the same pattern (Rand Lee, 4 Dec 2026 14:40); confirmed by arch-ab, 4 Dec 2026 15:39 (abd-231). It is enforced by the graph: when the land bead is poured, it gets a blocking edge from every open finding bead in the phase. The last sprint container alone is not enough, because it waits only for its own children, while a non-blocking finding and its fix and QA rounds sit under the phase bead. A finding is not a parent of the land bead, so these edges do not propagate blocking anywhere else (QA on PR #70).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004
