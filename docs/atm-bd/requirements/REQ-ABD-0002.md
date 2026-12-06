# Requirement: atm-bd start and stop order of plugin calls and phase registration

**Status:** Draft  
**Version:** 0.1.3  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  

---

## REQ-ABD-0002: atm-bd start and stop order of plugin calls and phase registration

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- atm-bd start MUST run phase registration after the plugin's start returns.
- When the plugin config loads successfully, atm-bd MUST perform the plugin stop sequence.
- When phase and team are readable, atm-bd stop MUST deregister the phase even if another shared field is invalid.
- When an invalid shared field prevents loading the plugin config, atm-bd stop MUST skip calling the plugin's stop.

### Rationale

The plugin prepares its own state before the hooks and cron that depend on it begin to fire, and those hooks and cron end before the plugin's stop tears that state down. Stop can call the plugin only when its config can be loaded; malformed shared config must not prevent deregistration, but it also cannot be passed to the plugin.

### Success Criteria

**Acceptance Criteria:**

- [ ] With valid inputs, run atm-bd start and verify the plugin's start was called before the first hook registration.
- [ ] Run atm-bd stop on a started phase and verify every hook of the phase is inactive in `atm hook list` and its cron is ended in `atm cron list` before the plugin's stop is called.
- [ ] Start a phase, remove `phase-lead` from its phase file, run atm-bd stop, and verify its hooks are inactive, its cron is ended, and the plugin's stop was called.
- [ ] Start a phase, make a shared field other than phase or team invalid, run atm-bd stop, and verify its hooks are inactive and its cron is ended.
- [ ] Start a phase, make a shared field invalid so plugin config cannot load, run atm-bd stop, and verify the phase is deregistered and the plugin's stop was not called.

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
