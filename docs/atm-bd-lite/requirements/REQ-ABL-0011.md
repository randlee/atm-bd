# Requirement: Profile but no root is refused

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-01  
**Owner:** Rand Lee  

---

## REQ-ABL-0011: Profile but no root is refused

**Status:** Draft  

### Requirement Statement

Definitions: A missing-root refusal is a refused answer that names the phase file's path and the missing `root` key. The profile check is the close check of REQ-ABL-0012 that finds whether the phase file has a profile that is a declared profile of the close hook (REQ-ABL-0004).

**MUST statements:**

- When the phase file has a declared profile of the close hook and has no `root` key, the close hook MUST return a missing-root refusal.

### Rationale

A phase file that names a declared profile claims the phase for the close hook, so letting the close through unverified is the wrong default; without a root, root membership cannot be decided, so the answer is refused rather than not-applicable.

### Success Criteria

**Acceptance Criteria:**

- [ ] Use a phase file whose profile is a declared profile of the close hook and that has no `root` key, and verify the close hook returns refused naming the phase file's path and the `root` key.
- [ ] Use a phase file with no `profile` key and no `root` key, and verify the close hook returns not-applicable (REQ-ABL-0012).
- [ ] Use a phase file whose profile is not a declared profile of the close hook and that has no `root` key, and verify the close hook returns not-applicable.

### Dependencies

**Related:**

- REQ-ABL-0004
- REQ-ABL-0006
- REQ-ABL-0012

### Implementation Notes

Source: `~/.config/atm/share/atm-bd/ab-lead-step3-rulings.md`, ruling (c): "A phase file that names a profile but has no `root`: refused, as a phase-file read failure naming the file and the missing key. Not not-applicable: the file claims the phase for this profile, so letting the close through unverified is the wrong default. Record it (one statement) beside REQ-ABL-0006." Consistent with REQ-ABL-0012: the profile check runs first, so a phase file whose profile is absent or not declared is answered not-applicable whether or not it has a root. `atm-bd verify --phase <x>` should report the same file as invalid; that belongs to the verify records. Anchor: none.