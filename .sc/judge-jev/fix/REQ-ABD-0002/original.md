# Requirement: atm-bd start and stop order of plugin calls and phase registration

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABD-0002: atm-bd start and stop order of plugin calls and phase registration

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- atm-bd start MUST run phase registration after the plugin's start returns.
- atm-bd stop MUST run the plugin's stop after phase deregistration.
- When phase and team are readable, atm-bd stop MUST deregister the phase even if another shared field is invalid.

### Rationale

The plugin prepares its own state before the hooks and cron that depend on it begin to fire, and those hooks and cron end before the plugin's stop tears that state down.

### Success Criteria

**Acceptance Criteria:**

- [ ] With valid inputs, run atm-bd start and verify the plugin's start was called before the first hook registration.
- [ ] Run atm-bd stop on a started phase and verify every hook of the phase is inactive in `atm hook list` and its cron is ended in `atm cron list` before the plugin's stop is called.
- [ ] Start a phase, remove `phase-lead` from its phase file, run atm-bd stop, and verify its hooks are inactive and its cron is ended.
- [ ] Start a phase, make a shared field other than phase or team invalid, run atm-bd stop, and verify its hooks are inactive and its cron is ended.

### Dependencies

**Requires:**

- REQ-ABL-0018
- REQ-ABL-0019

**Related:**

- REQ-ABD-0001
- REQ-ABD-0003

### Implementation Notes

Source: bead abd-kof, design approved by Rand 2 Dec 2026 11:35 (atm-bd-start-stop-design-1135.md). Phase registration is REQ-ABL-0018 and phase deregistration is REQ-ABL-0019, cited, not restated.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0001
