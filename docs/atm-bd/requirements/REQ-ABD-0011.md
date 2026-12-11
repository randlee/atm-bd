# Requirement: Dev/fix completed close needs decodable fix evidence

**Status:** Deprecated  
**Version:** 0.3.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0011: Dev/fix completed close needs decodable fix evidence

**Status:** Deprecated  

### Requirement Statement

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by arch-ai): records describe the one implementation that compiles; each profile owns its close hook. HookRequest::fix_evidence decoding is not implemented by any profile. The statements below are kept for history.

**MUST statements:**

- When HookRequest::fix_evidence returns a refusal for a completed close, the dev/fix close handler MUST answer refused with that refusal.
**MUST NOT statements:**

- When HookRequest::fix_evidence returns NotReproducible for a completed close, the dev/fix close handler MUST NOT answer refused with FIX_EVIDENCE.

### Rationale

Evidence is a git sha or not_reproducible. A bug that will not reproduce is valid dev/fix evidence: the completed close closes the bead, the QA bead opens, and quality-mgr decides what follows. FixEvidence keeps both variants (REQ-ABT-0021).

### Success Criteria

**Acceptance Criteria:**

- [ ] Send a completed close whose inline close report has no fix block, and verify the reply is refused with FIX_EVIDENCE.
- [ ] Send a completed close whose only fix block is {"not_reproducible": "text"} and verify the reply is not refused with FIX_EVIDENCE.

### Dependencies

**Related:**

- REQ-ABT-0021
- REQ-ABD-0010

### Implementation Notes

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). arch-ai relayed: "evidence = git sha for now; ONE shared hook in atm_bd; the plugin supplies only evidence verification; task.close dispatches by role through an outer switch in atm_bd.hook.run, dev/fix handler first." Correction (Rand Lee, 2 Dec 2026 15:01 PT, relayed by arch-ai): "not_reproducible IS valid dev/fix evidence. It closes the bead, the QA bead opens, and quality-mgr decides." The former statement refusing NotReproducible with FIX_EVIDENCE was replaced by that correction.

Diagram edges covered (ADR-ABD-0003, by decision and label): evidence "no block"; evidence "block doesn't decode"; evidence "not_reproducible (valid; QA bead opens, quality-mgr decides)"; evidence "fixed sha".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003
