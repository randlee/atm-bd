# Requirement: PhaseProfile protocol and plugin context

**Status:** Draft  
**Version:** 0.1.1  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  

---

## REQ-ABD-0004: PhaseProfile protocol and plugin context

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Each plugin package MUST provide a class that implements the PhaseProfile protocol.
- Every call atm-bd makes to a PhaseProfile method MUST pass the plugin context.

### Rationale

One protocol lets atm-bd run any plugin the phase config names. The plugin context gives the plugin what atm-bd has already parsed and resolved, so the plugin neither re-reads the phase config nor works out the main repo itself.

### Success Criteria

**Acceptance Criteria:**

- [ ] For atm-bd-lite, verify with a static type check that its PhaseProfile class satisfies the PhaseProfile protocol.
- [ ] With a test plugin that records its ctx, run atm-bd start and atm-bd stop and verify each ctx holds the phase config, plugin dict, team, beads repo path and main repo path.
- [ ] With external_repo set, verify the ctx main repo path is the primary checkout of external_repo; without it, of the repo that holds the phase config.

### Dependencies

**Related:**

- REQ-ABT-0023
- REQ-ABD-0001
- REQ-ABD-0002
- REQ-ABD-0036

### Implementation Notes

Source: bead abd-kof, design approved by Rand 2 Dec 2026 11:35 (atm-bd-start-stop-design-1135.md). Rules for when external_repo applies await abd-fht.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0001
