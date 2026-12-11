# Requirement: atm-bd start and stop are safe to run twice

**Status:** Draft  
**Version:** 0.1.2  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  

---

## REQ-ABD-0003: atm-bd start and stop are safe to run twice

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Running atm-bd start twice for a phase MUST leave the same phase registration as running it once.
- Running atm-bd stop twice for a phase MUST leave the same phase deregistration as running it once.

### Rationale

Restart is start again after stop, and there is no pause command, so either command may be run again on a phase in the state it leaves.

### Success Criteria

**Acceptance Criteria:**

- [ ] Run atm-bd start twice and verify `atm hook list` and `atm cron list` match their output after one run.
- [ ] Run atm-bd stop twice and verify the same.

### Dependencies

**Related:**

- REQ-ABD-0001
- REQ-ABD-0002

### Implementation Notes

Source: bead abd-kof, design approved by Rand 2 Dec 2026 11:35 (atm-bd-start-stop-design-1135.md).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0001
