# Requirement: A refused or cancelled close is otherwise accepted

**Status:** Deprecated  
**Version:** 0.3.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0017: A refused or cancelled close is otherwise accepted

**Status:** Deprecated  

### Requirement Statement

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by arch-ai): records describe the one implementation that compiles; each profile owns its close hook. Lite's own close hook implements these rules: REQ-ABL-0037 and REQ-ABL-0038. The statements below are kept for history.

**MUST statements:**

- Unless the closing agent holds the claim on the bead of a refused or cancelled close, the dev/fix close handler MUST answer with the close-and-trigger answer.

**MUST NOT statements:**

- The dev/fix close handler MUST NOT change the assignee of a bead.

### Rationale

Off the happy path the hook rejects only what the caller can fix, so a close never stalls: a bead someone else claimed, closed, or that is open, blocked, deferred or pinned is outside the caller's control. The assignee is kept so the lead sees who returned it and may reassign. The cron.trigger action runs the phase's cron at once so the returned bead is reconsidered without waiting for the next tick; ATM runs it only after the close succeeds, and ATM task hooks never re-invoke hooks for returned actions, so it cannot loop. The phase comes from the bead's `phase_bead` when set, not the request, as for an accepted completed close (REQ-ABD-0015, REQ-ABL-0020).

### Success Criteria

**Acceptance Criteria:**

- [ ] For each bd status (open, blocked, deferred, pinned, closed) and for in_progress or hooked with another assignee or none, send a refused close and a cancelled close for phase `b` on a bead whose metadata `phase_bead` is the root of phase `a`, and verify each reply is handled with exactly two actions: the task.close with the request's task id, outcome, reason, report, sender, recipient, team and dry_run, then cron.trigger with phase `a` and `delay_secs` 0.
- [ ] Send a refused close and a cancelled close for phase `b` on a bead with no metadata `phase_bead` that the caller does not hold, and verify the cron.trigger action names phase `b`.
- [ ] Verify through a bd wrapper that logs its calls that no bd update changes the assignee.

### Dependencies

**Related:**

- REQ-ABD-0016
- REQ-ABD-0015
- REQ-ABL-0020

### Implementation Notes

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). arch-ai relayed: "evidence = git sha for now; ONE shared hook in atm_bd; the plugin supplies only evidence verification; task.close dispatches by role through an outer switch in atm_bd.hook.run, dev/fix handler first."

Diagram edges covered (ADR-ABD-0003, by decision and label): claim "no".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003
