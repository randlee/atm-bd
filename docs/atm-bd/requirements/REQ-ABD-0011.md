# Requirement: Dev/fix completed close needs decodable sha evidence

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABD-0011: Dev/fix completed close needs decodable sha evidence

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When HookRequest::fix_evidence returns a refusal for a completed close, the dev/fix close handler MUST answer refused with that refusal.
- When HookRequest::fix_evidence returns NotReproducible for a completed close, the dev/fix close handler MUST answer refused with FIX_EVIDENCE.

### Rationale

Evidence is a git sha for now. A bug that will not reproduce is closed as refused, not completed, so not_reproducible evidence is not completion evidence in the dev/fix flow even though FixEvidence keeps the variant (REQ-ABT-0021) for hexide-lite.

### Success Criteria

**Acceptance Criteria:**

- [ ] Send a completed close whose inline close report has no fix block, and verify the reply is refused with FIX_EVIDENCE.
- [ ] Send a completed close whose only fix block is {"not_reproducible": "text"} and verify the reply is refused with FIX_EVIDENCE.

### Dependencies

**Related:**

- REQ-ABT-0021
- REQ-ABD-0010

### Implementation Notes

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). arch-ai relayed: "evidence = git sha for now; ONE shared hook in atm_bd; the plugin supplies only evidence verification; task.close dispatches by role through an outer switch in atm_bd.hook.run, dev/fix handler first."

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003