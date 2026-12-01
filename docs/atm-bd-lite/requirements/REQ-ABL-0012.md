# Requirement: Close hook failure precedence

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-01  
**Owner:** Rand Lee  

---

## REQ-ABL-0012: Close hook failure precedence

**Status:** Draft  

### Requirement Statement

Definitions: The close checks are four steps, in this order: (1) the phase-file read; (2) the profile check, which finds whether the phase file has a profile that is a declared profile of the close hook (REQ-ABL-0004); (3) the parent-chain walk, with its bead reads (REQ-ABL-0006, REQ-ABL-0007); (4) root membership, which finds whether the task belongs to the phase (REQ-ABL-0003). A close check decides when it gives an answer, and its result is that answer: the phase-file read gives refused when it fails; the profile check gives not-applicable when it fails; the parent-chain walk gives refused when a bead read fails; root membership gives REQ-ABL-0011's missing-root refusal when the phase file has no `root` key, and otherwise its membership answer. A close check that gives no answer does not decide.

**MUST statements:**

- The close hook MUST answer with the result of the first close check, in order, that decides.

### Rationale

A fixed order gives one answer when more than one failure is present. The profile check comes before the parent-chain walk, so a phase that does not run the close hook's profile is answered not-applicable without walking the parent chain.

### Success Criteria

**Acceptance Criteria:**

- [ ] Make the phase-file read fail for a task whose parent bead read would also fail, and verify the close hook returns refused naming the phase-file read.
- [ ] Use a phase file with no `profile` key for a task whose parent bead read would fail, and verify the close hook returns not-applicable and reads no parent bead.
- [ ] Use a phase file whose profile is not a declared profile of the close hook, and verify the close hook returns not-applicable and reads no parent bead.
- [ ] Make a parent bead read fail with a declared profile, and verify the close hook returns refused before deciding root membership.
- [ ] Use a phase file with an undeclared profile and no `root` key, and verify the close hook returns not-applicable; use a phase file with a declared profile and no `root` key, and verify the close hook returns a missing-root refusal.
- [ ] With no failure, verify the answer follows root membership.

### Dependencies

**Related:**

- REQ-ABL-0003
- REQ-ABL-0004
- REQ-ABL-0006
- REQ-ABL-0007
- REQ-ABL-0011

### Implementation Notes

Source: `~/.config/atm/share/atm-bd/ab-lead-step3-rulings.md`, ruling (d): "Failure precedence: agreed as proposed. Phase-file read failure → refused; profile absent or not declared → not-applicable, no chain walk; chain read failure or cycle → refused; then root membership. Record it as one statement." Anchor: none. Ruling (arch-ai, 1 Dec, "STOP and undo: parent-chain ownership"): bd refuses a cycle when a parent edge is written, so close check (3) has no cycle check; the two criteria that used a cycle now use a failing parent bead read.