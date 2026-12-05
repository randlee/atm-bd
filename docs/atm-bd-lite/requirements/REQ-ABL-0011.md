# Requirement: Profile but no root is refused

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0011: Profile but no root is refused

**Status:** Draft  

### Requirement Statement

Definitions: A missing-root refusal is a refused answer that names the phase file's path and the missing `root` key. Declared profiles are as in REQ-ABL-0004.

**MUST statements:**

- When the phase file has a declared profile of the task.assign hook and has no `root` key, the task.assign hook MUST return a missing-root refusal.

### Rationale

A phase file that names a declared profile claims the phase for the task.assign hook, so letting the assignment through unverified is the wrong default; without a root, the task.assign hook cannot decide root membership, so the answer is refused rather than not-applicable.

### Success Criteria

**Acceptance Criteria:**

- [ ] Use a phase file whose profile is a declared profile of the task.assign hook and that has no `root` key, and verify the task.assign hook returns refused naming the phase file's path and the `root` key.
- [ ] Use a phase file with no `profile` key and no `root` key, and verify the task.assign hook returns not-applicable.
- [ ] Use a phase file whose profile is not a declared profile of the task.assign hook and that has no `root` key, and verify the task.assign hook returns not-applicable.

### Dependencies

**Related:**

- REQ-ABL-0004
- REQ-ABL-0006
- REQ-ABL-0012

### Implementation Notes

Source: `~/.config/atm/share/atm-bd/ab-lead-step3-rulings.md`, ruling (c): "A phase file that names a profile but has no `root`: refused, as a phase-file read failure naming the file and the missing key. Not not-applicable: the file claims the phase for this profile, so letting the close through unverified is the wrong default. Record it (one statement) beside REQ-ABL-0006." Consistent with REQ-ABL-0012: the profile check runs first, so a phase file whose profile is absent or not declared is answered not-applicable whether or not it has a root. `atm-bd verify --phase <x>` should report the same file as invalid; that belongs to the verify records. Anchor: none. Ruling (ab-lead, 2 Dec, on PR #31): REQ-ABL-0011 stays because assign still needs `root`; it is narrowed to the task.assign hook only, following Rand, 2 Dec 11:20 (relayed by arch-ai): "the assignee/ownership check belongs to task.assign only; remove the close-path ownership check."
