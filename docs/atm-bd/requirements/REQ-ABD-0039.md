# Requirement: The cron command runs the commands its method returns

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-06  
**Last Updated:** 2026-12-19  
**Owner:** Rand Lee  

---

## REQ-ABD-0039: The cron command runs the commands its method returns

**Status:** Draft  

> **Removed (19 Dec 2026):** the two `queues` statements (the JSON object holds the lists the profile `queues` method returns, and `atm-bd queues` does not run its commands) and their `queues` acceptance criteria are removed. `queues` is a profile method that returns the exit status, with the copied command as its core default (REQ-ABD-0036, ADR-ABD-0011). The `cron` statement stays.

### Requirement Statement

**MUST statements:**

- `atm-bd cron --phase <x>` MUST run every atm command that the `cron` method of the phase's profile returns.

### Rationale

REQ-ABD-0036 has the core call the `cron` method of the phase's profile; this record says what the command line does with what it returns. A cron tick decides and the core acts, as it does for `start` and `stop`, so a profile's `cron` stays a function that returns commands.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a test profile whose `cron` method returns `[["atm", "send", "dev", "work"]]`, `atm-bd cron --phase <x>` runs the command `atm send dev work` once and exits 0.
- [ ] With a test profile that overrides no method, `atm-bd cron --phase <x>` runs no atm command and exits 0.
- [ ] With a phase file that names a profile that is not installed, `atm-bd cron --phase <x>` exits 1 with one error line that names the profile and `atm-bd install <profile>`.

### Dependencies

**Related:**

- REQ-ABD-0036
- REQ-ABD-0030

### Implementation Notes

Source: the atm-bd extensibility design (MVP), locked by Rand Lee, 5 Dec 2026 15:33 PT ("agree to the design"), CLI reference: `atm-bd cron --phase <x>` is "one tick: one cache read, close pass, assign pass; returns atm commands". The `AtmCommand` type says "The core runs it". Bead abd-1ua.49 (ab-lead, 6 Dec 2026). The core default (`cron` returns no command) is unchanged by this record.

### Related Documents

**Requirements:**

- REQ-ABD-0036
