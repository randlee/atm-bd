# Requirement: The queues command runs the verify check and reports its findings

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-08  
**Last Updated:** 2026-12-08  
**Owner:** Rand Lee  

---

## REQ-ABD-0041: The queues command runs the verify check and reports its findings

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm-bd queues --phase <x>` MUST run the same phase check that `atm-bd verify --phase <x>` runs.
- `atm-bd queues --phase <x>` MUST add a `findings` list to its JSON object.
- The `findings` list MUST hold one line for each finding that the check reports.
- The `findings` list MUST hold the error line of a check that fails.
- `atm-bd queues --phase <x>` MUST print the five queue lists when the check fails.

**MUST NOT statements:**

- The core MUST NOT hold a second copy of the phase check for `atm-bd queues`.

### Rationale

Rand Lee: the phase check must be "called by atm-bd queues (and any errors reported)". A person or agent reading the queues sees in the same output whether the phase is valid. The queues still print when the check fails, so a broken phase can be read and repaired.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a test profile whose `validate` method returns a blocking finding `blocked-1` and a non-blocking finding `info`, `atm-bd queues --phase <x>` exits 0 and prints a JSON object whose `findings` starts with `Finding blocked-1 (blocking=true)` and `Finding info (blocking=false)`, then holds the `PLUGIN_FINDINGS` error line.
- [ ] In the same run, the printed object holds the five queue lists.
- [ ] With a test profile whose `validate` method returns no finding and checks that pass, `atm-bd queues --phase <x>` prints `findings` as an empty list.
- [ ] `atm-bd queues --phase <x>` calls the `validate` method of the phase's profile.
- [ ] `cli.py` has one function for the phase check, called by `verify`, `start` and `queues`.

### Dependencies

**Related:**

- REQ-ABD-0039
- REQ-ABD-0036

### Implementation Notes

Source: Rand Lee, 7 Dec 2026, verbatim: "atm-bd validate --phase x is required to be called in /atm-bd-planning and /hexide-bd-planning before merge of plan or plan update to develop. it should also be called by atm-bd queues (and any errors reported)". Rand Lee, 7 Dec 2026: "if it is already called verify, verify is fine." Bead abd-1ua.96 (ab-lead, 8 Dec 2026). The check is the `_preflight` function in `cli.py`: phase lead, installed version, the bead list, then the profile's `validate`. `atm-bd queues` runs it without `--override`. Reporting the findings in the JSON object, and exiting 0 when the check fails, are the choices of this version.

### Related Documents

**Requirements:**

- REQ-ABD-0039
- REQ-ABD-0036
