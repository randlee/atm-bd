# Requirement: Close hook failure precedence

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0012: Close hook failure precedence

**Status:** Draft  

### Requirement Statement

Definitions: The close checks are two steps, in this order: (1) the phase-file read; (2) the profile check, which finds whether the phase file has a profile that is a declared profile of the close hook (REQ-ABL-0004). A close check decides when it gives an answer, and its result is that answer: the phase-file read gives refused when it fails; the profile check gives not-applicable when it fails. A close check that gives no answer does not decide.

**MUST statements:**

- The close hook MUST answer with the result of the first close check, in order, that decides.

### Rationale

A fixed order gives one answer when more than one failure is present. The close hook does not walk the parent chain or decide root membership: the ownership check belongs to the task.assign hook (REQ-ABL-0003, REQ-ABL-0013).

### Success Criteria

**Acceptance Criteria:**

- [ ] Make the phase-file read fail, and verify the close hook returns refused naming the phase-file read.
- [ ] Use a phase file with no `profile` key, and verify the close hook returns not-applicable.
- [ ] Use a phase file whose profile is not a declared profile of the close hook, and verify the close hook returns not-applicable.

### Dependencies

**Related:**

- REQ-ABL-0003
- REQ-ABL-0004
- REQ-ABL-0006
- REQ-ABL-0013

### Implementation Notes

Source: `~/.config/atm/share/atm-bd/ab-lead-step3-rulings.md`, ruling (d): "Failure precedence: agreed as proposed. Phase-file read failure → refused; profile absent or not declared → not-applicable, no chain walk; chain read failure or cycle → refused; then root membership. Record it as one statement." Anchor: none. Ruling (arch-ai, 1 Dec, "STOP and undo: parent-chain ownership"): bd refuses a cycle when a parent edge is written, so close check (3) has no cycle check; the two criteria that used a cycle now use a failing parent bead read. Ruling (Rand, 2 Dec 11:20, relayed by arch-ai): "the assignee/ownership check belongs to task.assign only; remove the close-path ownership check." Close checks (3) parent-chain walk and (4) root membership were removed by that ruling.
