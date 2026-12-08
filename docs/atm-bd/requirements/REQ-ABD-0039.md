# Requirement: The cron command runs the commands its method returns, and the queues command prints its method's value

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-06  
**Last Updated:** 2026-12-06  
**Owner:** Rand Lee  

---

## REQ-ABD-0039: The cron command runs the commands its method returns, and the queues command prints its method's value

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm-bd cron --phase <x>` MUST run every atm command that the `cron` method of the phase's profile returns.
- `atm-bd queues --phase <x>` MUST print the value that the `queues` method of the phase's profile returns as one JSON object.

**MUST NOT statements:**

- `atm-bd queues --phase <x>` MUST NOT run an atm command.

### Rationale

REQ-ABD-0036 has the core call the `cron` and `queues` methods of the phase's profile; this record says what the command line does with what they return. A cron tick decides and the core acts, as it does for `start` and `stop`, so a profile's `cron` stays a function that returns commands. `queues` is a read: its value is printed for a person or an agent and nothing is sent.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a test profile whose `cron` method returns `[["atm", "send", "dev", "work"]]`, `atm-bd cron --phase <x>` runs the command `atm send dev work` once and exits 0.
- [ ] With a test profile whose `queues` method returns `Queues(["a"], ["b"], ["c"], ["d"], [["atm", "send", "dev", "work"]])`, `atm-bd queues --phase <x>` prints a JSON object whose `ready` is `["a"]`, `assigned` is `["b"]`, `in_flight` is `["c"]`, `blocked` is `["d"]` and `next_actions` is `[["atm", "send", "dev", "work"]]`.
- [ ] In the same run, `atm-bd queues --phase <x>` runs no atm command.
- [ ] With a test profile that overrides no method, `atm-bd cron --phase <x>` runs no atm command and exits 0.
- [ ] With a test profile that overrides no method, `atm-bd queues --phase <x>` prints a JSON object whose five lists are empty.
- [ ] With a phase file that names a profile that is not installed, `atm-bd cron --phase <x>` exits 1 with one error line that names the profile and `atm-bd install <profile>`.
- [ ] With a phase file that names a profile that is not installed, `atm-bd queues --phase <x>` exits 1 with one error line that names the profile and `atm-bd install <profile>`.

### Dependencies

**Related:**

- REQ-ABD-0036
- REQ-ABD-0030

### Implementation Notes

Source: the atm-bd extensibility design (MVP), locked by Rand Lee, 5 Dec 2026 15:33 PT ("agree to the design"), CLI reference: `atm-bd cron --phase <x>` is "one tick: one cache read, close pass, assign pass; returns atm commands", and `atm-bd queues --phase <x>` is "beads as ready, assigned, in flight, blocked, plus cron's next actions". The `AtmCommand` type says "The core runs it". Bead abd-1ua.49 (ab-lead, 6 Dec 2026). The design names no output format for `queues`; one JSON object with the five lists of `Queues` is the choice of this version. The core defaults (`cron` returns no command, `queues` returns five empty lists) are unchanged by this record.

### Related Documents

**Requirements:**

- REQ-ABD-0036
