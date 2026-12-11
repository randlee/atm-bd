# Requirement: A hook's bd read failure is refused for retry

**Status:** Deprecated  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0005: A hook's bd read failure is refused for retry

**Status:** Deprecated  

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by arch-ai): records describe the one implementation that compiles; each profile owns its close hook and atm-bd ships no shared close hook, so the shared BdCli hook read is deleted. The statements below are kept for history.

### Requirement Statement

**MUST statements:**

- When a bd read fails, a hook MUST answer refused with the bd-read error.

### Rationale

A failed bd read, such as dolt's "workspace gate busy", says nothing about whether the task belongs to the phase, so answering not-applicable would let a task skip its phase's checks. One error id with a retry remedy tells the agent to try again.

### Success Criteria

**Acceptance Criteria:**

- [ ] Make the BdCli read fail (for example a fake bd that exits non-zero) for a task whose phase file exists, run each hook, and verify the reply is refused with the bd-read error's ErrorId and remedy.
- [ ] In the same setup verify no hook answers not-applicable.

### Dependencies

**Related:**

- REQ-ABL-0006
- REQ-ABL-0020

### Implementation Notes

Source: design for atm-bd-orchestration #1029 (ab-lead, 2 Dec 2026, share/atm-bd/1029-shared-module-design.md), approved by arch-ai 2 Dec with changes (a) and (b). REQ-ABL-0006 holds the close hook's read refusal; this record applies one error id to every hook. The ErrorId name awaits ab-lead's approval.

Diagram edges covered (ADR-ABD-0003, by decision and label): bead "read fails"; inbox "read fails".

Ruling (hex-lead review of #39, accepted by ab-lead, 2 Dec): the inbox read a hook makes with atm read for its inbox check is a bd read, refused with CACHE_UNAVAILABLE naming the read.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0002
