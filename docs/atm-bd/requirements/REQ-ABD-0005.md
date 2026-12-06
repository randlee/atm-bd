# Requirement: A hook's bd read failure is refused for retry

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABD-0005: A hook's bd read failure is refused for retry

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When a bd read fails, a hook MUST answer refused with the bd-read error.

### Rationale

A failed bd read, such as dolt's "workspace gate busy", says nothing about whether the task belongs to the phase, so answering not-applicable would let a task skip its phase's checks. One error id with a retry remedy tells the agent to try again.

### Success Criteria

**Acceptance Criteria:**

- [ ] Make the task.close hook's `bd show` or `bd ready` call fail with a controlled command result and verify the hook refuses with a retryable error.

### Dependencies

**Related:**

- REQ-ABL-0020

### Implementation Notes

Source: design for atm-bd-orchestration #1029 (ab-lead, 2 Dec 2026, share/atm-bd/1029-shared-module-design.md), approved by arch-ai 2 Dec with changes (a) and (b). The task.close hook refuses when it cannot complete its bead-status or ready-work read.

Ruling (hex-lead review of #39, accepted by ab-lead, 2 Dec): the inbox read a hook makes with atm read for its inbox check is a bd read, refused with CACHE_UNAVAILABLE naming the read.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0002
