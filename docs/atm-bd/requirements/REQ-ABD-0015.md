# Requirement: Dev/fix completed close is accepted when every check passes

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABD-0015: Dev/fix completed close is accepted when every check passes

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When no completed-close check refuses, the dev/fix close handler MUST answer pass-through.

**MUST NOT statements:**

- The dev/fix close handler MUST NOT assign the next bead.

### Rationale

pass-through lets ATM run the normal close. Assigning next work belongs to the phase's cron; after atm-core 1.6.7+ the accept paths will add a cron.trigger action, which needs a new record.

### Success Criteria

**Acceptance Criteria:**

- [ ] Send a completed close with valid evidence, a closed bead and a clear inbox and verify the reply is pass-through.
- [ ] In the same run, verify through a bd wrapper that logs its calls that no bd update sets an assignee.

### Dependencies

**Related:**

- REQ-ABD-0010

### Implementation Notes

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). arch-ai relayed: "evidence = git sha for now; ONE shared hook in atm_bd; the plugin supplies only evidence verification; task.close dispatches by role through an outer switch in atm_bd.hook.run, dev/fix handler first."

Diagram edges covered (ADR-ABD-0003, by decision and label): inbox "clear".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003
