# Requirement: The plugin verifies dev/fix evidence

**Status:** Deprecated  
**Version:** 0.3.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0012: The plugin verifies dev/fix evidence

**Status:** Deprecated  

### Requirement Statement

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by arch-ai): records describe the one implementation that compiles; each profile owns its close hook. verify_dev_evidence is not implemented by any profile. The statements below are kept for history.

**MUST statements:**

- When atm-bd-lite verify_dev_evidence returns a refusal for a completed close, the atm-bd-lite dev/fix close handler MUST answer refused with that refusal.
- The atm-bd-lite dev/fix close handler MUST invoke verify_dev_evidence for completed closes.

### Rationale

The atm-bd-lite close flow checks that a fixed sha is a commit in the local repository (REQ-ABD-0010). Its evidence verification checks only the format of its layer block (REQ-ABL-0021). Each profile owns its own task hooks and cron.

### Success Criteria

**Acceptance Criteria:**

- [ ] With atm-bd-lite verify_dev_evidence returning a refusal, send a completed close with valid sha evidence and verify the reply is refused with that refusal's ErrorId.
- [ ] Verify the atm-bd-lite dev/fix close handler invokes verify_dev_evidence for a completed close.

### Dependencies

**Related:**

- REQ-ABD-0004
- REQ-ABD-0010

### Implementation Notes

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). The current decision scopes this flow to atm-bd-lite; each profile owns its task hooks and cron. Ruling (Rand Lee, 3 Dec 2026 15:42, Q29): the fix-sha git check moves into the lite close flow, so verify_dev_evidence no longer verifies the sha.

Diagram edges covered (ADR-ABD-0003, by decision and label): verify "refusal"; verify "none".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003
