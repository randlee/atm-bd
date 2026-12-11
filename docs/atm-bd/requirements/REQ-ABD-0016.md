# Requirement: A refused or cancelled close returns the bead first

**Status:** Deprecated  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0016: A refused or cancelled close returns the bead first

**Status:** Deprecated  

### Requirement Statement

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by arch-ai): records describe the one implementation that compiles; each profile owns its close hook. Lite's own close hook implements these rules: REQ-ABL-0037. The statements below are kept for history.

**MUST statements:**

- When the closing agent holds the claim on the bead of a refused or cancelled close, the dev/fix close handler MUST answer refused with BEAD_STILL_CLAIMED.
- The fix of a refused answer with BEAD_STILL_CLAIMED MUST tell the closing agent to run `bd update <id> --status open`.

### Rationale

A refused or cancelled close means the agent cannot or must not do the work, so the bead must go back to open for the lead to reassign. Only the caller can release its own claim, so this is the one refusal off the happy path.

### Success Criteria

**Acceptance Criteria:**

- [ ] For bd status in_progress and hooked, with the closing agent as assignee, send a refused close and a cancelled close and verify each reply is refused with BEAD_STILL_CLAIMED.
- [ ] Verify the refusal's remedy text contains `bd update <id> --status open` with the bead id.

### Dependencies

**Related:**

- REQ-ABD-0017

### Implementation Notes

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). arch-ai relayed: "evidence = git sha for now; ONE shared hook in atm_bd; the plugin supplies only evidence verification; task.close dispatches by role through an outer switch in atm_bd.hook.run, dev/fix handler first."

Diagram edges covered (ADR-ABD-0003, by decision and label): outcome "refused"; outcome "cancelled"; claim "yes"; claim "yes, hooked".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003
