# Requirement: Dev/fix completed close is accepted when every check passes

**Status:** Deprecated  
**Version:** 0.3.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0015: Dev/fix completed close is accepted when every check passes

**Status:** Deprecated  

### Requirement Statement

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by arch-ai): records describe the one implementation that compiles; each profile owns its close hook. Lite's own close hook implements these rules: REQ-ABL-0036 and REQ-ABL-0038. The statements below are kept for history.

**MUST statements:**

- When no completed-close check refuses, the dev/fix close handler MUST answer with the close-and-trigger answer.

**MUST NOT statements:**

- The dev/fix close handler MUST NOT assign the next bead.

### Rationale

The matching task.close action lets ATM run the normal close; the cron.trigger action then runs the phase's cron at once, so assigning the next work stays with the cron without waiting for its next tick. ATM runs the trigger only after the close succeeds, and ATM task hooks never re-invoke hooks for returned actions, so the trigger cannot loop. The phase comes from the bead's `phase_bead` when set, not the request, because a team that works in two repositories sends a task to the hooks of both (REQ-ABL-0020).

### Success Criteria

**Acceptance Criteria:**

- [ ] Send a completed close for phase `b` with valid evidence, a closed bead whose metadata `phase_bead` is the root of phase `a`, and a clear inbox, and verify the reply is handled with exactly two actions: the task.close with the request's task id, outcome, reason, report, sender, recipient, team and dry_run, then cron.trigger with phase `a` and `delay_secs` 0.
- [ ] Send a completed close for phase `b` with valid evidence, a closed bead with no metadata `phase_bead`, and a clear inbox, and verify the cron.trigger action names phase `b`.
- [ ] In the first run, verify through a bd wrapper that logs its calls that no bd update sets an assignee.

### Dependencies

**Related:**

- REQ-ABD-0010
- REQ-ABL-0020

### Implementation Notes

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). arch-ai relayed: "evidence = git sha for now; ONE shared hook in atm_bd; the plugin supplies only evidence verification; task.close dispatches by role through an outer switch in atm_bd.hook.run, dev/fix handler first."

Diagram edges covered (ADR-ABD-0003, by decision and label): inbox "clear".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003
