# Requirement: atm-bd start checks

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-05
**Owner:** Rand Lee  

---

## REQ-ABD-0001: atm-bd start checks

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- atm-bd start MUST refuse unless the caller is the configured phase lead, with a typed error and a remedy naming the phase lead.
- When a start check fails, atm-bd start MUST exit non-zero with the standard error.
- atm-bd start MUST run the plugin's start only after every start check passes.

### Rationale

A failed check leaves nothing to undo because nothing has changed yet: the plugin's start is the first step that changes anything, and phase registration follows it (REQ-ABD-0002).

### Success Criteria

**Acceptance Criteria:**

- [ ] Run atm-bd start as an agent other than the phase lead and verify a typed refusal names the lead and leaves plugin start and registration unchanged.
- [ ] With a phase config missing team, run atm-bd start and verify a non-zero exit, an ErrorId, message and remedy on output, and that the plugin's start was not called and `atm hook list` and `atm cron list` are unchanged.
- [ ] With a plugin whose validate returns a Finding whose `blocking` is true, run atm-bd start and verify the same.
- [ ] With a plugin whose validate returns only Findings whose `blocking` is false, run atm-bd start and verify each Finding is written to output, the plugin's start is called, and the exit is zero.

### Dependencies

**Requires:**

- REQ-ABT-0023

**Related:**

- REQ-ABD-0002
- REQ-ABD-0003
- REQ-ABD-0004

### Implementation Notes

Source: arch-ab's 5 Dec 2026 ruling for abd-ye4.49 requires the caller to be the phase lead. Bead abd-kof, design approved by Rand 2 Dec 2026 11:35 (atm-bd-start-stop-design-1135.md). Only a Finding whose `blocking` is true fails start; a non-blocking Finding is written to output and start continues (ab-lead, QA on PR #57).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0001
