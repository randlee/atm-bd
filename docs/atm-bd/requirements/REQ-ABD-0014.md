# Requirement: Dev/fix completed close needs a clear inbox

**Status:** Deprecated  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0014: Dev/fix completed close needs a clear inbox

**Status:** Deprecated  

### Requirement Statement

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by arch-ai): records describe the one implementation that compiles; each profile owns its close hook. The inbox check is not implemented by any profile. The statements below are kept for history.

**MUST statements:**

- When the closing agent has an uncleared inbox, the dev/fix close handler MUST answer refused to a completed close with INBOX_NOT_CLEAR.

### Rationale

An agent that finishes with unread messages or pending acks may have missed instructions for the work it is closing; the refusal nags it to read and acknowledge first. The remedy text comes from the INBOX_NOT_CLEAR Fix (REQ-ABT-0020).

### Success Criteria

**Acceptance Criteria:**

- [ ] With a closed bead and valid evidence, give the closing agent one unread message, send a completed close and verify the reply is refused with INBOX_NOT_CLEAR.
- [ ] Repeat with one pending ack and no unread message and verify the same.

### Dependencies

**Related:**

- REQ-ABT-0020
- REQ-ABD-0010

### Implementation Notes

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). arch-ai relayed: "evidence = git sha for now; ONE shared hook in atm_bd; the plugin supplies only evidence verification; task.close dispatches by role through an outer switch in atm_bd.hook.run, dev/fix handler first."

Diagram edges covered (ADR-ABD-0003, by decision and label): inbox "unread"; inbox "pending ack".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003
