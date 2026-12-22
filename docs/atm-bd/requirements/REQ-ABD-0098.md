# Requirement: atm-bd queues reports every collector's view of the phase

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-22  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABD-0098: atm-bd queues reports every collector's view of the phase

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- Each run of `atm-bd queues` MUST print the host line.
- When the phase's root bead is closed, `atm-bd queues` MUST print `phase <x> is closed` followed by the same report it prints for an open phase.

### Rationale

The host line shows CPU load and free disk on every run because a loaded host is the usual cause of a bd timeout; showing it every time lets a reader connect a timeout alert to its cause. A closed phase is reported in full so a reader can inspect a phase that was just completed and verify it was not closed prematurely.

### Success Criteria

**Acceptance Criteria:**

- [ ] A test runs `atm-bd queues` on an open phase with every collector succeeding and checks that the output contains a line starting `host:`.
- [ ] A test runs `atm-bd queues` on a phase whose root bead is closed and checks that the output contains `phase <x> is closed` and the same report sections as for the same phase while open.

### Dependencies

Source: docs/plans/phase-m/requirements.md rules 11 and 13.