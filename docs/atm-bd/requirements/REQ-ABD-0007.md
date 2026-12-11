# Requirement: atm_bd.hook.run refuses on any exception

**Status:** Deprecated  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0007: atm_bd.hook.run refuses on any exception

**Status:** Deprecated  

### Requirement Statement

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by arch-ai): records describe the one implementation that compiles; each profile owns its close hook and atm-bd ships no shared close hook. Lite's own close hook implements this rule: REQ-ABL-0034. The statements below are kept for history.

**MUST statements:**

- When an exception is raised during atm_bd.hook.run, atm_bd.hook.run MUST write a standard refusal.

### Rationale

A hook that crashes writes no reply, and ATM cannot tell the agent what failed. Turning every exception into a refusal gives one reply shape and one error format.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a policy that raises, call atm_bd.hook.run and verify stdout holds one refused HookReply carrying an ErrorId, message and remedy from the atm-bd-types error table.
- [ ] With a stdin that is not a valid HookRequest, verify the same.

### Dependencies

**Related:**

- REQ-ABD-0005

### Implementation Notes

Source: design for atm-bd-orchestration #1029 (ab-lead, 2 Dec 2026, share/atm-bd/1029-shared-module-design.md), approved by arch-ai 2 Dec with changes (a) and (b).

Diagram edges covered (ADR-ABD-0003, by decision and label): request "no"; request "yes".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0002
