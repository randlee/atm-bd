# Requirement: A refused or cancelled close is otherwise accepted

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABD-0017: A refused or cancelled close is otherwise accepted

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Unless the closing agent holds the claim on the bead of a refused or cancelled close, the dev/fix close handler MUST answer pass-through.

**MUST NOT statements:**

- The dev/fix close handler MUST NOT change the assignee of a bead.

### Rationale

Off the happy path the hook rejects only what the caller can fix, so a close never stalls: a bead someone else claimed, closed, or that is open, blocked, deferred or pinned is outside the caller's control. The assignee is kept so the lead sees who returned it and may reassign.

### Success Criteria

**Acceptance Criteria:**

- [ ] For each bd status (open, blocked, deferred, pinned, closed) and for in_progress or hooked with another assignee or none, send a refused close and a cancelled close and verify each reply is pass-through.
- [ ] Verify through a bd wrapper that logs its calls that no bd update changes the assignee.

### Dependencies

**Related:**

- REQ-ABD-0016

### Implementation Notes

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). arch-ai relayed: "evidence = git sha for now; ONE shared hook in atm_bd; the plugin supplies only evidence verification; task.close dispatches by role through an outer switch in atm_bd.hook.run, dev/fix handler first."

Diagram edges covered (ADR-ABD-0003, by decision and label): claim "no".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003
