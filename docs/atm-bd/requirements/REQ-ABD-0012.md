# Requirement: The plugin verifies dev/fix evidence

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  

---

## REQ-ABD-0012: The plugin verifies dev/fix evidence

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When verify_dev_evidence returns a refusal for a completed close, the dev/fix close handler MUST answer refused with that refusal.
- The PhaseProfile protocol MUST declare the method verify_dev_evidence.

### Rationale

The plugin supplies only evidence verification; everything else in the close flow is shared in atm_bd, including the check that a fixed sha is a commit in the local repository (REQ-ABD-0010). Plugins no longer verify the sha: atm-bd-lite checks only the format of its layer block (REQ-ABL-0021), and hexide-bd adds any further checks it needs.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a PhaseProfile whose verify_dev_evidence returns a refusal, send a completed close with valid sha evidence and verify the reply is refused with that refusal's ErrorId.
- [ ] Verify the PhaseProfile protocol in atm_bd.profile declares verify_dev_evidence(req, bead) returning a refusal or None.

### Dependencies

**Related:**

- REQ-ABD-0004
- REQ-ABD-0010

### Implementation Notes

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). arch-ai relayed: "evidence = git sha for now; ONE shared hook in atm_bd; the plugin supplies only evidence verification; task.close dispatches by role through an outer switch in atm_bd.hook.run, dev/fix handler first." Ruling (Rand Lee, 3 Dec 2026 15:42, Q29): the fix-sha git check moves into the shared close flow, so verify_dev_evidence no longer verifies the sha.

Diagram edges covered (ADR-ABD-0003, by decision and label): verify "refusal"; verify "none".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003
