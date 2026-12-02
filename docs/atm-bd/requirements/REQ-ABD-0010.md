# Requirement: Dev/fix completed-close checks run in order

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABD-0010: Dev/fix completed-close checks run in order

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- For a completed close, the dev/fix close handler MUST answer with the refusal of the first completed-close check, in order, that refuses.

### Rationale

The diagram runs evidence, plugin verification, bead state and inbox in that order; a fixed order gives one answer when more than one check fails, and the cheapest remedy the caller can act on comes first.

### Success Criteria

**Acceptance Criteria:**

- [ ] Send a completed close that fails every completed-close check and verify the reply is the FIX_EVIDENCE refusal.
- [ ] Repeat with each earlier check made to pass in turn and verify the reply is the refusal of the next failing check: the plugin's refusal, then BEAD_NOT_CLOSED, then INBOX_NOT_CLEAR.

### Dependencies

**Related:**

- REQ-ABD-0011
- REQ-ABD-0012
- REQ-ABD-0013
- REQ-ABD-0014
- REQ-ABD-0015

### Implementation Notes

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). arch-ai relayed: "evidence = git sha for now; ONE shared hook in atm_bd; the plugin supplies only evidence verification; task.close dispatches by role through an outer switch in atm_bd.hook.run, dev/fix handler first."

Diagram edges covered (ADR-ABD-0003, by decision and label): outcome "completed"; evidence "fixed sha"; evidence "not_reproducible (valid; QA bead opens, quality-mgr decides)"; verify "none"; closed "closed".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003
