# Requirement: task.close dispatches by bead role

**Status:** Superseded
**Superseded By:** REQ-ABD-0084  
**Version:** 0.1.1  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0009: task.close dispatches by bead role

**Status:** Superseded
**Superseded By:** REQ-ABD-0084  

### Requirement Statement

Superseded by REQ-ABD-0084 under the signed phase-d hook-router design; the statements below are kept for history.

**MUST statements:**

- When atm_bd.hook.run receives a task close whose bead role is dev or fix, atm_bd.hook.run MUST pass the task close to the dev/fix close handler.
- When atm_bd.hook.run receives a task close whose bead role has no close handler, atm_bd.hook.run MUST answer not-applicable.

### Rationale

The atm-bd-lite hook dispatches by role, letting the dev/fix handler ship first and a QA close handler be added later without changing it. Each profile owns its own task hooks and cron. A role with no handler is another hook's work, so it must not block the close.

### Success Criteria

**Acceptance Criteria:**

- [ ] Run atm_bd.hook.run on a task close whose bead role is dev, and again for fix, and verify the dev/fix close handler is called once with that request.
- [ ] Run atm_bd.hook.run on a task close whose bead role is qa while no QA close handler exists, and verify the reply is not-applicable.

### Dependencies

**Related:**

- REQ-ABD-0007
- REQ-ABL-0020

### Implementation Notes

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). arch-ai relayed: "evidence = git sha for now; ONE shared hook in atm_bd; the plugin supplies only evidence verification; task.close dispatches by role through an outer switch in atm_bd.hook.run, dev/fix handler first."

Diagram edges covered (ADR-ABD-0003, by decision and label): route "stage:dev or stage:fix"; route "stage:qa".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003
