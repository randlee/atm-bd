# Requirement: Dev/fix completed close needs the bead closed

**Status:** Deprecated  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0013: Dev/fix completed close needs the bead closed

**Status:** Deprecated  

### Requirement Statement

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by arch-ai): records describe the one implementation that compiles; each profile owns its close hook. Lite's own close hook implements this rule: REQ-ABL-0036. The statements below are kept for history.

**MUST statements:**

- When the bead of a completed close is not closed, the dev/fix close handler MUST answer refused with BEAD_NOT_CLOSED.

### Rationale

A completed task whose bead is still open leaves the tracker wrong. The caller can fix it: close the bead, or close the task as refused. The remedy text comes from the BEAD_NOT_CLOSED Fix (REQ-ABT-0019).

### Success Criteria

**Acceptance Criteria:**

- [ ] For each bd status other than closed (open, in_progress, hooked, blocked, deferred, pinned), send a completed close that passes the evidence checks and verify the reply is refused with BEAD_NOT_CLOSED.

### Dependencies

**Related:**

- REQ-ABT-0019
- REQ-ABD-0010

### Implementation Notes

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). arch-ai relayed: "evidence = git sha for now; ONE shared hook in atm_bd; the plugin supplies only evidence verification; task.close dispatches by role through an outer switch in atm_bd.hook.run, dev/fix handler first."

Diagram edges covered (ADR-ABD-0003, by decision and label): closed "open"; closed "in_progress"; closed "hooked"; closed "blocked"; closed "deferred"; closed "pinned".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003
